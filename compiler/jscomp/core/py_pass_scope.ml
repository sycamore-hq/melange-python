(* Copyright (C) 2026 Nathan Sculli
 *
 * This program is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public
 * License along with this program. If not, see
 * <https://www.gnu.org/licenses/>. *)

(* Rename keyword bindings without merging distinct source identifiers. *)

let is_hard_keyword = Py_keywords.is_hard_keyword

let is_forbidden_target name = is_hard_keyword name || name = "__debug__"

let root path = List.hd (String.split_on_char '.' path)
let hard_path path = List.exists is_hard_keyword (String.split_on_char '.' path)

type helpers = {
  builtins_name : string;
  module_temp : string;
  mutable needs_builtins : bool;
  fresh : string -> string;
}

let builtin_attr helpers name = Py.Attr (Py.Name helpers.builtins_name, name)

let builtin_call helpers name args =
  helpers.needs_builtins <- true;
  Py.Call (builtin_attr helpers name, args)

let rec map_expr_with rename builtin = function
  | Py.RawExpr _ as e -> e
  | Py.Name name -> Py.Name (rename name)
  | Py.Call (fn, args) ->
      Py.Call
        ( map_expr_with rename builtin fn,
          List.map (map_expr_with rename builtin) args )
  (* Compiler operations use Runtime, never a source Name. Qualify range
     through the fresh builtin alias even in raw IR with a range binding. *)
  | Py.Runtime ("range", args) ->
      builtin_call builtin "range" (List.map (map_expr_with rename builtin) args)
  | Py.Runtime (fn, args) ->
      Py.Runtime (fn, List.map (map_expr_with rename builtin) args)
  | Py.Attr (x, n) when is_hard_keyword n ->
      builtin_call builtin "getattr"
        [ map_expr_with rename builtin x; Py.Str n ]
  | Py.Attr (x, n) -> Py.Attr ((map_expr_with rename builtin) x, n)
  | Py.Subscript (a, b) ->
      Py.Subscript
        ((map_expr_with rename builtin) a, (map_expr_with rename builtin) b)
  | Py.Unary (op, x) -> Py.Unary (op, (map_expr_with rename builtin) x)
  | Py.Binary (op, a, b) ->
      Py.Binary
        (op, (map_expr_with rename builtin) a, (map_expr_with rename builtin) b)
  | Py.Boolean (op, a, b) ->
      Py.Boolean
        (op, (map_expr_with rename builtin) a, (map_expr_with rename builtin) b)
  | Py.Compare (op, a, b) ->
      Py.Compare
        (op, (map_expr_with rename builtin) a, (map_expr_with rename builtin) b)
  | Py.IfExp { test; body; orelse } ->
      Py.IfExp
        {
          test = (map_expr_with rename builtin) test;
          body = (map_expr_with rename builtin) body;
          orelse = (map_expr_with rename builtin) orelse;
        }
  | Py.Tuple xs -> Py.Tuple (List.map (map_expr_with rename builtin) xs)
  | Py.List xs -> Py.List (List.map (map_expr_with rename builtin) xs)
  | Py.Dict xs ->
      Py.Dict
        (List.map
           (fun (a, b) ->
             ((map_expr_with rename builtin) a, (map_expr_with rename builtin) b))
           xs)
  | Py.Lambda { params; body } ->
      Py.Lambda
        {
          params = List.map rename params;
          body = (map_expr_with rename builtin) body;
        }
  | (Py.Unit | Py.Bool _ | Py.Int _ | Py.Num _ | Py.Str _) as expr -> expr

let rec map_target_with rename builtin = function
  | Py.TargetName n -> Py.TargetName (rename n)
  | Py.TargetTuple xs ->
      Py.TargetTuple (List.map (map_target_with rename builtin) xs)
  | Py.TargetAttr (x, n) -> Py.TargetAttr ((map_expr_with rename builtin) x, n)
  | Py.TargetSubscript (a, b) ->
      Py.TargetSubscript
        ((map_expr_with rename builtin) a, (map_expr_with rename builtin) b)

(* Imported external names and attributes stay unchanged; only local bindings
   are renamed. Add an alias if an unaliased import binds a Python keyword. *)
let map_alias rename (external_name, alias) =
  let bound = Option.value ~default:(root external_name) alias in
  let mapped = rename bound in
  (external_name, if alias <> None || mapped <> bound then Some mapped else None)

let rec map_stmt_with rename builtin = function
  | Py.Assign (name, expr) ->
      Py.Assign (rename name, (map_expr_with rename builtin) expr)
  | Py.Set (t, e) ->
      Py.Set
        ((map_target_with rename builtin) t, (map_expr_with rename builtin) e)
  | Py.AugAssign (t, op, e) ->
      Py.AugAssign
        ( (map_target_with rename builtin) t,
          op,
          (map_expr_with rename builtin) e )
  | Py.Expr expr -> Py.Expr ((map_expr_with rename builtin) expr)
  | Py.Return expr -> Py.Return ((map_expr_with rename builtin) expr)
  | Py.Function { name; params; body } ->
      Py.Function
        {
          name = rename name;
          params = List.map rename params;
          body = (map_block_with rename builtin) body;
        }
  | Py.If (cond, then_, else_) ->
      Py.If
        ( (map_expr_with rename builtin) cond,
          (map_block_with rename builtin) then_,
          (map_block_with rename builtin) else_ )
  | Py.For { target; iter; body } ->
      Py.For { target = rename target;
               iter = map_expr_with rename builtin iter;
               body = map_block_with rename builtin body }
  | Py.While { test; body } ->
      Py.While
        {
          test = (map_expr_with rename builtin) test;
          body = (map_block_with rename builtin) body;
        }
  | Py.Try { body; handlers; orelse; finalbody } ->
      Py.Try
        {
          body = (map_block_with rename builtin) body;
          handlers =
            List.map
              (fun (h : Py.handler) ->
                {
                  Py.type_ = Option.map (map_expr_with rename builtin) h.type_;
                  name = Option.map rename h.name;
                  body = (map_block_with rename builtin) h.body;
                })
              handlers;
          orelse = Option.map (map_block_with rename builtin) orelse;
          finalbody = Option.map (map_block_with rename builtin) finalbody;
        }
  | Py.Raise { exc; cause } ->
      Py.Raise
        {
          exc = Option.map (map_expr_with rename builtin) exc;
          cause = Option.map (map_expr_with rename builtin) cause;
        }
  | Py.Import xs -> Py.Import (List.map (map_alias rename) xs)
  | Py.ImportFrom { module_; names } ->
      Py.ImportFrom { module_; names = List.map (map_alias rename) names }
  | Py.Global xs -> Py.Global (List.map rename xs)
  | Py.Nonlocal xs -> Py.Nonlocal (List.map rename xs)
  | (Py.RawStmt _ | Py.Pass | Py.Break | Py.Continue) as stmt -> stmt

and map_block_with rename builtin stmts =
  let builtin_call = builtin_call builtin in
  let import_module path fromlist =
    let rec leading_dots i =
      if i < String.length path && path.[i] = '.' then leading_dots (i + 1)
      else i
    in
    let level = leading_dots 0 in
    let module_ = String.sub path level (String.length path - level) in
    builtin_call "__import__"
      [
        Py.Str module_;
        builtin_call "globals" [];
        builtin_call "locals" [];
        Py.Tuple (List.map (fun name -> Py.Str name) fromlist);
        Py.Int level;
      ]
  in
  let rec has_keyword_target = function
    | Py.TargetAttr (_, name) -> is_forbidden_target name
    | Py.TargetTuple targets -> List.exists has_keyword_target targets
    | Py.TargetName _ | Py.TargetSubscript _ -> false
  in
  let rec assign target value =
    match target with
    | Py.TargetAttr (obj, name) when is_forbidden_target name ->
        let saved = builtin.fresh "__melange_value" in
        [
          Py.Assign (saved, value);
          Py.Expr
            (builtin_call "setattr"
               [ map_expr_with rename builtin obj; Py.Str name; Py.Name saved ]);
        ]
    | Py.TargetTuple targets ->
        let names =
          List.map (fun _ -> builtin.fresh "__melange_unpack") targets
        in
        (* Unpack one level before assigning children, preserving Python's
           left-to-right target evaluation and partial assignments on failure. *)
        Py.Set
          (Py.TargetTuple (List.map (fun n -> Py.TargetName n) names), value)
        :: List.concat
             (List.map2
                (fun target name -> assign target (Py.Name name))
                targets names)
    | target -> [ Py.Set (map_target_with rename builtin target, value) ]
  in
  List.concat_map
    (function
      | Py.Set (target, value) when has_keyword_target target ->
          assign target (map_expr_with rename builtin value)
      | Py.AugAssign (Py.TargetAttr (obj, name), op, value)
        when is_forbidden_target name ->
          let saved_obj = builtin.fresh "__melange_object" in
          let saved_value = builtin.fresh "__melange_value" in
          [
            Py.Assign (saved_obj, map_expr_with rename builtin obj);
            Py.Assign
              ( saved_value,
                builtin_call "getattr" [ Py.Name saved_obj; Py.Str name ] );
            Py.AugAssign
              (Py.TargetName saved_value, op, map_expr_with rename builtin value);
            Py.Expr
              (builtin_call "setattr"
                 [ Py.Name saved_obj; Py.Str name; Py.Name saved_value ]);
          ]
      | Py.Import xs ->
          if
            List.exists
              (fun (path, alias) ->
                hard_path path
                || alias = None
                   && root path <> path
                   && rename (root path) <> root path)
              xs
          then
            List.map
              (fun (path, alias) ->
                let bound =
                  match alias with Some name -> name | None -> root path
                in
                Py.Assign
                  ( rename bound,
                    import_module path (if alias = None then [] else [ "" ]) ))
              xs
          else [ Py.Import (List.map (map_alias rename) xs) ]
      | Py.ImportFrom { module_; names }
        when hard_path module_
             || List.exists (fun (name, _) -> is_hard_keyword name) names ->
          (* Load the requested names together, as a Python from-import does,
           and retain the original external attribute spelling in getattr. *)
          let module_name = builtin.module_temp in
          Py.Assign (module_name, import_module module_ (List.map fst names))
          :: List.map
               (fun (name, alias) ->
                 let bound = rename (Option.value ~default:name alias) in
                 let modules = builtin.fresh "__melange_modules" in
                 let full_name = builtin.fresh "__melange_import_name" in
                 let parent_name = builtin.fresh "__melange_module_name" in
                 let missing =
                   Py.Raise
                     {
                       exc =
                         Some
                           (builtin_call "ImportError"
                              [
                                Py.Str
                                  ("cannot import name '" ^ name ^ "' from '"
                                 ^ module_ ^ "'");
                              ]);
                       cause = None;
                     }
                 in
                 Py.Try
                   {
                     body =
                       [
                         Py.Assign
                           ( bound,
                             builtin_call "getattr"
                               [ Py.Name module_name; Py.Str name ] );
                       ];
                     handlers =
                       [
                         {
                           Py.type_ =
                             Some (builtin_attr builtin "AttributeError");
                           name = None;
                           body =
                             [
                               (* During circular imports a child can be cached before
                          its parent gains an attribute. Only a nonempty string
                          __name__ can identify that child in sys.modules. *)
                               Py.Assign
                                 ( parent_name,
                                   builtin_call "getattr"
                                     [
                                       Py.Name module_name;
                                       Py.Str "__name__";
                                       Py.Unit;
                                     ] );
                               Py.If
                                 ( Py.Boolean
                                     ( Py.And,
                                       builtin_call "isinstance"
                                         [
                                           Py.Name parent_name;
                                           builtin_attr builtin "str";
                                         ],
                                       Py.Compare
                                         ( Py.NotEq,
                                           Py.Name parent_name,
                                           Py.Str "" ) ),
                                   [
                                     Py.Assign
                                       ( full_name,
                                         Py.Binary
                                           ( Py.Add,
                                             Py.Name parent_name,
                                             Py.Str ("." ^ name) ) );
                                     Py.Assign
                                       ( modules,
                                         Py.Attr
                                           ( builtin_call "__import__"
                                               [ Py.Str "sys" ],
                                             "modules" ) );
                                     Py.If
                                       ( Py.Compare
                                           ( Py.In,
                                             Py.Name full_name,
                                             Py.Name modules ),
                                         [
                                           Py.Assign
                                             ( bound,
                                               Py.Subscript
                                                 ( Py.Name modules,
                                                   Py.Name full_name ) );
                                         ],
                                         [ missing ] );
                                   ],
                                   [ missing ] );
                             ];
                         };
                       ];
                     orelse = None;
                     finalbody = None;
                   })
               names
      | stmt -> [ map_stmt_with rename builtin stmt ])
    stmts

module Names = Set.Make (String)

(* Reserve identifiers across the whole program, including nested scopes and
   references. A stable injective map also preserves global/nonlocal references
   without requiring Python's lexical binding resolution here. *)
let apply program =
  let used = ref Names.empty in
  let collect name =
    used := Names.add name !used;
    name
  in
  let collector =
    {
      builtins_name = "";
      module_temp = "";
      needs_builtins = false;
      fresh = (fun _ -> "__collect_temp");
    }
  in
  ignore (map_block_with collect collector program);
  (* Import roots are binding sites even for an unaliased dotted path. *)
  let mappings = Hashtbl.create 16 in
  let fresh base =
    let rec choose candidate =
      if Names.mem candidate !used then choose (candidate ^ "_") else candidate
    in
    let name = choose base in
    used := Names.add name !used;
    name
  in
  let builtin =
    {
      builtins_name = fresh "__melange_builtins";
      module_temp = fresh "__melange_import_module";
      needs_builtins = false;
      fresh;
    }
  in
  let renamed name =
    if not (Py_keywords.is_binding_reserved name) then name
    else
      match Hashtbl.find_opt mappings name with
      | Some mapped -> mapped
      | None ->
          let mapped = fresh (name ^ "_") in
          Hashtbl.add mappings name mapped;
          mapped
  in
  let mapped = map_block_with renamed builtin program in
  (* Dynamic imports and keyword attributes require builtins. The alias is
     fresh, so source bindings named __import__, getattr, or builtins cannot
     shadow these generated operations. *)
  if builtin.needs_builtins then
    Py.Import [ ("builtins", Some builtin.builtins_name) ] :: mapped
  else mapped
