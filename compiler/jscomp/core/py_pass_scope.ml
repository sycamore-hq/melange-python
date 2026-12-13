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

let is_keyword = function
  | "False" | "None" | "True" | "and" | "as" | "assert" | "async" | "await"
  | "break" | "case" | "class" | "continue" | "def" | "del" | "elif" | "else"
  | "except" | "finally" | "for" | "from" | "global" | "if" | "import" | "in"
  | "is" | "lambda" | "match" | "nonlocal" | "not" | "or" | "pass" | "raise"
  | "return" | "try" | "type" | "while" | "with" | "yield" ->
      true
  | _ -> false

let is_hard_keyword name =
  is_keyword name && not (List.mem name [ "match"; "case"; "type" ])

let root path = List.hd (String.split_on_char '.' path)
let hard_path path = List.exists is_hard_keyword (String.split_on_char '.' path)

let rec map_expr_with rename = function
  | Py.Name name -> Py.Name (rename name)
  | Py.Call (fn, args) ->
      Py.Call (map_expr_with rename fn, List.map (map_expr_with rename) args)
  | Py.Runtime (fn, args) ->
      Py.Runtime (fn, List.map (map_expr_with rename) args)
  | Py.Attr (x, n) -> Py.Attr ((map_expr_with rename) x, n)
  | Py.Subscript (a, b) ->
      Py.Subscript ((map_expr_with rename) a, (map_expr_with rename) b)
  | Py.Unary (op, x) -> Py.Unary (op, (map_expr_with rename) x)
  | Py.Binary (op, a, b) ->
      Py.Binary (op, (map_expr_with rename) a, (map_expr_with rename) b)
  | Py.Boolean (op, a, b) ->
      Py.Boolean (op, (map_expr_with rename) a, (map_expr_with rename) b)
  | Py.Compare (op, a, b) ->
      Py.Compare (op, (map_expr_with rename) a, (map_expr_with rename) b)
  | Py.IfExp { test; body; orelse } ->
      Py.IfExp
        {
          test = (map_expr_with rename) test;
          body = (map_expr_with rename) body;
          orelse = (map_expr_with rename) orelse;
        }
  | Py.Tuple xs -> Py.Tuple (List.map (map_expr_with rename) xs)
  | Py.List xs -> Py.List (List.map (map_expr_with rename) xs)
  | Py.Dict xs ->
      Py.Dict
        (List.map
           (fun (a, b) -> ((map_expr_with rename) a, (map_expr_with rename) b))
           xs)
  | Py.Lambda { params; body } ->
      Py.Lambda
        { params = List.map rename params; body = (map_expr_with rename) body }
  | (Py.Unit | Py.Bool _ | Py.Int _ | Py.Num _ | Py.Str _) as expr -> expr

let rec map_target_with rename = function
  | Py.TargetName n -> Py.TargetName (rename n)
  | Py.TargetTuple xs -> Py.TargetTuple (List.map (map_target_with rename) xs)
  | Py.TargetAttr (x, n) -> Py.TargetAttr ((map_expr_with rename) x, n)
  | Py.TargetSubscript (a, b) ->
      Py.TargetSubscript ((map_expr_with rename) a, (map_expr_with rename) b)

(* Imported external names and attributes stay unchanged; only local bindings
   are renamed. Add an alias if an unaliased import binds a Python keyword. *)
let map_alias rename (external_name, alias) =
  let bound = Option.value ~default:(root external_name) alias in
  let mapped = rename bound in
  (external_name, if alias <> None || mapped <> bound then Some mapped else None)

type helpers = {
  builtins_name : string;
  module_temp : string;
  mutable dynamic_imports : bool;
}

let rec map_stmt_with rename builtin = function
  | Py.Assign (name, expr) ->
      Py.Assign (rename name, (map_expr_with rename) expr)
  | Py.Set (t, e) ->
      Py.Set ((map_target_with rename) t, (map_expr_with rename) e)
  | Py.AugAssign (t, op, e) ->
      Py.AugAssign ((map_target_with rename) t, op, (map_expr_with rename) e)
  | Py.Expr expr -> Py.Expr ((map_expr_with rename) expr)
  | Py.Return expr -> Py.Return ((map_expr_with rename) expr)
  | Py.Function { name; params; body } ->
      Py.Function
        {
          name = rename name;
          params = List.map rename params;
          body = (map_block_with rename builtin) body;
        }
  | Py.If (cond, then_, else_) ->
      Py.If
        ( (map_expr_with rename) cond,
          (map_block_with rename builtin) then_,
          (map_block_with rename builtin) else_ )
  | Py.While { test; body } ->
      Py.While
        {
          test = (map_expr_with rename) test;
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
                  Py.type_ = Option.map (map_expr_with rename) h.type_;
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
          exc = Option.map (map_expr_with rename) exc;
          cause = Option.map (map_expr_with rename) cause;
        }
  | Py.Import xs -> Py.Import (List.map (map_alias rename) xs)
  | Py.ImportFrom { module_; names } ->
      Py.ImportFrom { module_; names = List.map (map_alias rename) names }
  | Py.Global xs -> Py.Global (List.map rename xs)
  | Py.Nonlocal xs -> Py.Nonlocal (List.map rename xs)
  | (Py.Pass | Py.Break | Py.Continue) as stmt -> stmt

and map_block_with rename builtin stmts =
  let builtin_call name args =
    Py.Call (Py.Attr (Py.Name builtin.builtins_name, name), args)
  in
  let import_module path fromlist =
    builtin.dynamic_imports <- true;
    builtin_call "__import__"
      [
        Py.Str path;
        builtin_call "globals" [];
        builtin_call "locals" [];
        Py.Tuple (List.map (fun name -> Py.Str name) fromlist);
        Py.Int 0;
      ]
  in
  List.concat_map
    (function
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
                 Py.Assign
                   ( rename (Option.value ~default:name alias),
                     builtin_call "getattr" [ Py.Name module_name; Py.Str name ]
                   ))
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
    { builtins_name = ""; module_temp = ""; dynamic_imports = false }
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
      dynamic_imports = false;
    }
  in
  let renamed name =
    if not (is_keyword name) then name
    else
      match Hashtbl.find_opt mappings name with
      | Some mapped -> mapped
      | None ->
          let mapped = fresh (name ^ "_") in
          Hashtbl.add mappings name mapped;
          mapped
  in
  let mapped = map_block_with renamed builtin program in
  (* Only dynamic imports require access to builtins. The alias is fresh, so
     source bindings named __import__, getattr, or builtins cannot shadow it. *)
  if builtin.dynamic_imports then
    Py.Import [ ("builtins", Some builtin.builtins_name) ] :: mapped
  else mapped

let map_expr expr =
  match apply [ Py.Expr expr ] with
  | [ Py.Expr expr ] -> expr
  | _ -> assert false
