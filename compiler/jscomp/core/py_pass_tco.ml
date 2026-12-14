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

(* SPDX-License-Identifier: LGPL-2.1-or-later *)

(* Rewrite self and classified mutual tail calls to constant-stack drivers. *)

(* Every Return is a function exit, including returns nested in a static
   catch's one-shot loop. Never descend into another function. *)
let rec rewrite_returns ?(dispatch = fun _ _ -> None) ~self ~arity ~tail ~finish ~recur stmts =
  let hit = ref false in
  let rec block tail xs = List.concat_map (stmt tail) xs
  and stmt tail = function
    | Py.Return (Py.Call (Py.Name name, args))
      when tail && name = self && List.length args = arity ->
        hit := true; recur args
    | Py.Return (Py.Call (Py.Name name, args) as value) when tail ->
        (match dispatch name args with
        | Some stmts -> hit := true; stmts
        | None -> finish value)
    | Py.Return value -> finish value
    | Py.If (test, yes, no) ->
        [Py.If (test, block tail yes, block tail no)]
    | Py.While {test; body} ->
        [Py.While {test; body = block tail body}]
    | Py.For {target; iter; body} ->
        [Py.For {target; iter; body = block tail body}]
    | Py.Try {body; handlers; orelse; finalbody} ->
        (* The call in a protected body must execute before its handler goes
           out of scope. Finally also runs after returns from handlers. *)
        let handler_tail = tail && finalbody = None in
        [Py.Try {body = block false body;
          handlers = List.map (fun (h : Py.handler) ->
            {h with body = block handler_tail h.body}) handlers;
          orelse = Option.map (block handler_tail) orelse;
          finalbody = Option.map (block false) finalbody}]
    | stmt -> [stmt]
  in
  let result = block tail stmts in
  result, !hit

let rec has_loop = function
  | Py.While _ | Py.For _ -> true
  | Py.If (_, a, b) -> List.exists has_loop (a @ b)
  | Py.Try {body; handlers; orelse; finalbody} ->
      List.exists has_loop body
      || List.exists (fun (h : Py.handler) -> List.exists has_loop h.body) handlers
      || List.exists (Option.fold ~none:false ~some:(List.exists has_loop))
           [orelse; finalbody]
  | _ -> false

(* Detect functions that need a fresh set of closure cells each iteration. *)
let rec closure_expr nested = function
  | Py.RawExpr _ -> true
  | Py.Name _ -> nested
  | Py.Lambda { body; _ } -> closure_expr true body
  | Py.Call (fn, args) ->
      closure_expr nested fn || List.exists (closure_expr nested) args
  | Py.Runtime (_, args) -> List.exists (closure_expr nested) args
  | Py.Attr (obj, _) | Py.Unary (_, obj) -> closure_expr nested obj
  | Py.Subscript (a, b)
  | Py.Binary (_, a, b)
  | Py.Boolean (_, a, b)
  | Py.Compare (_, a, b) ->
      closure_expr nested a || closure_expr nested b
  | Py.IfExp { test; body; orelse } ->
      List.exists (closure_expr nested) [ test; body; orelse ]
  | Py.Tuple xs | Py.List xs -> List.exists (closure_expr nested) xs
  | Py.Dict xs ->
      List.exists
        (fun (a, b) -> closure_expr nested a || closure_expr nested b)
        xs
  | Py.Unit | Py.Bool _ | Py.Int _ | Py.Num _ | Py.Str _ -> false

let rec closure_target nested = function
  | Py.TargetName _ -> false
  | Py.TargetTuple xs -> List.exists (closure_target nested) xs
  | Py.TargetAttr (obj, _) -> closure_expr nested obj
  | Py.TargetSubscript (a, b) -> closure_expr nested a || closure_expr nested b

let rec closure_stmt nested = function
  | Py.Function { body; _ } -> List.exists (closure_stmt true) body
  | Py.Assign (_, e) | Py.Expr e | Py.Return e -> closure_expr nested e
  | Py.Set (t, e) | Py.AugAssign (t, _, e) ->
      closure_target nested t || closure_expr nested e
  | Py.If (test, body, orelse) ->
      closure_expr nested test
      || List.exists (closure_stmt nested) (body @ orelse)
  | Py.For { iter; body; _ } ->
      closure_expr nested iter || List.exists (closure_stmt nested) body
  | Py.While { test; body } ->
      closure_expr nested test || List.exists (closure_stmt nested) body
  | Py.Try { body; handlers; orelse; finalbody } ->
      List.exists (closure_stmt nested) body
      || List.exists
           (fun (h : Py.handler) ->
             Option.fold ~none:false ~some:(closure_expr nested) h.type_
             || List.exists (closure_stmt nested) h.body)
           handlers
      || List.exists
           (Option.fold ~none:false ~some:(List.exists (closure_stmt nested)))
           [ orelse; finalbody ]
  | Py.Raise { exc; cause } ->
      List.exists
        (Option.fold ~none:false ~some:(closure_expr nested))
        [ exc; cause ]
  | Py.RawStmt _ -> true
  | Py.Nonlocal names -> nested && names <> []
  | Py.Pass | Py.Break | Py.Continue | Py.Import _ | Py.ImportFrom _
  | Py.Global _ ->
      false

(* A syntactic call to self need not call this function if its name is
   rebound. Check every binding form, conservatively including nested scopes
   (which can also write global/nonlocal bindings), before rewriting calls. *)
let rec binds_target name = function
  | Py.TargetName target -> target = name
  | Py.TargetTuple targets -> List.exists (binds_target name) targets
  | Py.TargetAttr _ | Py.TargetSubscript _ -> false

let binds_alias name (path, alias) =
  match alias with
  | Some bound -> bound = name
  | None -> List.hd (String.split_on_char '.' path) = name

let rec binds_stmt name = function
  | Py.Assign (target, _) -> target = name
  | Py.Set (target, _) | Py.AugAssign (target, _, _) -> binds_target name target
  | Py.Function { name = target; params; body } ->
      target = name || List.mem name params || List.exists (binds_stmt name) body
  | Py.For { target; body; _ } ->
      target = name || List.exists (binds_stmt name) body
  | Py.While { body; _ } -> List.exists (binds_stmt name) body
  | Py.If (_, body, orelse) ->
      List.exists (binds_stmt name) body || List.exists (binds_stmt name) orelse
  | Py.Try { body; handlers; orelse; finalbody } ->
      List.exists (binds_stmt name) body
      || List.exists
           (fun (h : Py.handler) ->
             h.name = Some name || List.exists (binds_stmt name) h.body)
           handlers
      || List.exists
           (Option.fold ~none:false ~some:(List.exists (binds_stmt name)))
           [ orelse; finalbody ]
  | Py.Import aliases -> List.exists (binds_alias name) aliases
  | Py.ImportFrom { names; _ } ->
      List.exists
        (fun (external_name, alias) ->
          external_name = "*" || Option.value ~default:external_name alias = name)
        names
  | Py.Global names | Py.Nonlocal names -> List.mem name names
  | Py.RawStmt _ | Py.Expr _ | Py.Return _ | Py.Pass | Py.Break | Py.Continue | Py.Raise _ -> false

let maybe_loop fresh name params body =
  if List.mem name params || List.exists (binds_stmt name) body then body
  else
    let arity = List.length params in
    if List.exists (closure_stmt false) body || List.exists has_loop body then
      (* The driver never recurses. Calling this helper allocates fresh cells
         for ALL iteration locals and parameters, including shared nonlocal
         mutable bindings. Returning a tagged next-argument tuple also crosses
         arbitrary static-catch loops without an ambiguous Python continue. *)
      let step = fresh "_mel_py_tco_step" and result = fresh "_mel_py_tco_result" in
      let finish value = [Py.Return (Py.Tuple [Py.Bool false; value])] in
      let recur args =
        [Py.Return (Py.Tuple [Py.Bool true; Py.Tuple args])] in
      let step_body, hit =
        rewrite_returns ~self:name ~arity ~tail:true ~finish ~recur body in
      if not hit then body else
      [Py.Function {name = step; params;
         body = step_body @ finish Py.Unit};
       Py.While {test = Py.Bool true; body =
         [Py.Assign (result, Py.Call (Py.Name step, List.map (fun p -> Py.Name p) params));
          Py.If (Py.Subscript (Py.Name result, Py.Int 0),
            [Py.Set (Py.TargetTuple (List.map (fun p -> Py.TargetName p) params),
               Py.Subscript (Py.Name result, Py.Int 1))],
            [Py.Return (Py.Subscript (Py.Name result, Py.Int 1))])]}]
    else
      let recur args =
        (* Tuple RHS evaluation finishes before any parameter is assigned. *)
        [Py.Set (Py.TargetTuple (List.map (fun p -> Py.TargetName p) params),
           Py.Tuple args); Py.Continue] in
      let body, hit = rewrite_returns ~self:name ~arity ~tail:true
          ~finish:(fun value -> [Py.Return value]) ~recur body in
      if hit then [Py.While {test = Py.Bool true; body}] else body

let rec map_stmt recursive fresh = function
  | Py.Function { name; params; body } ->
      let body = List.map (map_stmt recursive fresh) body in
      Py.Function { name; params; body = if List.mem name recursive then maybe_loop fresh name params body else body }
  | Py.If (cond, then_, else_) ->
      Py.If (cond, List.map (map_stmt recursive fresh) then_, List.map (map_stmt recursive fresh) else_)
  | Py.For { target; iter; body } ->
      Py.For { target; iter; body = List.map (map_stmt recursive fresh) body }
  | Py.While { test; body } -> Py.While { test; body = List.map (map_stmt recursive fresh) body }
  (* Never rewrite returns across try: handlers/finally must observe the
     original call and its exceptions before returning to the caller. *)
  | Py.Try { body; handlers; orelse; finalbody } ->
      Py.Try
        {
          body = List.map (map_stmt recursive fresh) body;
          handlers =
            List.map
              (fun (h : Py.handler) ->
                { h with body = List.map (map_stmt recursive fresh) h.body })
              handlers;
          orelse = Option.map (List.map (map_stmt recursive fresh)) orelse;
          finalbody = Option.map (List.map (map_stmt recursive fresh)) finalbody;
        }
  | ( Py.Assign _ | Py.Set _ | Py.AugAssign _ | Py.Expr _ | Py.Return _
    | Py.RawStmt _ | Py.Pass | Py.Break | Py.Continue | Py.Raise _ | Py.Import _
    | Py.ImportFrom _ | Py.Global _ | Py.Nonlocal _ ) as stmt ->
      stmt

(* One driver per classified SCC. Each member has a step function so every
   iteration gets fresh parameter and local cells, as in self TCO. A tagged
   return crosses static-exit loops without targeting their continue. Wrappers
   retain source arity and remain valid as exports and higher-order values. *)
let mutual_loop fresh members =
  (* Raw code may define ordinary Python names that the IR collector cannot
     see. Use the same reserved namespace as lowering, in addition to IR
     freshness, for every binding visible from an iteration body. *)
  let width = List.fold_left (fun n (_, ps, _) -> max n (List.length ps)) 0 members in
  let pad args = args @ List.init (width - List.length args) (fun _ -> Py.Unit) in
  let driver = fresh "_mel_py_tco_dispatch" in
  let state = fresh "_mel_py_tco_state" and result = fresh "_mel_py_tco_result" in
  let slots = List.init width (fun _ -> fresh "_mel_py_tco_arg") in
  let steps = List.map (fun _ -> fresh "_mel_py_tco_step") members in
  let finish value = [Py.Return (Py.Tuple [Py.Bool false; value])] in
  let dispatch name args =
    let rec find i = function
      | [] -> None
      | (target, params, _) :: rest ->
          if name = target && List.length args = List.length params then
            Some [Py.Return (Py.Tuple [Py.Bool true;
              Py.Tuple (Py.Int i :: pad args)])]
          else find (i + 1) rest in
    find 0 members in
  let helpers = List.map2 (fun step (_, params, body) ->
    let body, _ = rewrite_returns ~dispatch ~self:"" ~arity:(-1)
      ~tail:true ~finish ~recur:(fun _ -> assert false) body in
    Py.Function {name = step; params; body = body @ finish Py.Unit}) steps members in
  let rec select i members steps = match members, steps with
    | (_, params, _) :: rest, step :: more ->
        [Py.If (Py.Compare (Py.Eq, Py.Name state, Py.Int i),
          [Py.Assign (result, Py.Call (Py.Name step,
            List.mapi (fun j _ -> Py.Name (List.nth slots j)) params))],
          select (i + 1) rest more)]
    | _ -> [] in
  let loop = Py.While {test = Py.Bool true; body =
    select 0 members steps @
    [Py.If (Py.Subscript (Py.Name result, Py.Int 0),
      [Py.Set (Py.TargetTuple (List.map (fun n -> Py.TargetName n) (state :: slots)),
        Py.Subscript (Py.Name result, Py.Int 1))],
      [Py.Return (Py.Subscript (Py.Name result, Py.Int 1))])]} in
  Py.Function {name = driver; params = state :: slots; body = helpers @ [loop]} ::
  List.mapi (fun i (name, params, _) -> Py.Function {name; params;
    body = [Py.Return (Py.Call (Py.Name driver,
      Py.Int i :: pad (List.map (fun n -> Py.Name n) params)))]}) members

let rec mutual_block groups fresh block =
  let functions = List.filter_map (function
    | Py.Function {name; params; body} -> Some (name, params, body)
    | _ -> None) block in
  let present = List.filter (fun names -> List.for_all (fun name ->
    List.exists (fun (n, _, _) -> name = n) functions) names) groups in
  let emitted = ref [] in
  List.concat_map (fun stmt -> match stmt with
    | Py.Function {name; params; body} ->
        (match List.find_opt (List.mem name) present with
        | Some names ->
            if List.mem name !emitted then [] else (
              emitted := names @ !emitted;
              mutual_loop fresh (List.map (fun name ->
                let (_, params, body) = List.find (fun (n, _, _) -> n = name) functions in
                name, params, mutual_block groups fresh body) names))
        | None -> [Py.Function {name; params; body = mutual_block groups fresh body}])
    | Py.If (c, a, b) -> [Py.If (c, mutual_block groups fresh a, mutual_block groups fresh b)]
    | Py.While {test; body} -> [Py.While {test; body = mutual_block groups fresh body}]
    | Py.For {target; iter; body} -> [Py.For {target; iter; body = mutual_block groups fresh body}]
    | Py.Try {body; handlers; orelse; finalbody} ->
        [Py.Try {body = mutual_block groups fresh body;
          handlers = List.map (fun (h : Py.handler) ->
            {h with body = mutual_block groups fresh h.body}) handlers;
          orelse = Option.map (mutual_block groups fresh) orelse;
          finalbody = Option.map (mutual_block groups fresh) finalbody}]
    | stmt -> [stmt]) block

(* Lowering supplies only names from Recursive groups. The empty default
   makes raw/non-recursive IR opt out; a same-spelled outer name is not self. *)
let apply ?(recursive = []) ?(mutual = []) program =
  (* Reuse the complete IR name traversal, reserving references as well as
     bindings so generated helper names cannot shadow an enclosing variable. *)
  let used = Hashtbl.create 32 in
  let collect name = Hashtbl.replace used name (); name in
  let collector : Py_pass_scope.helpers =
    { builtins_name = ""; module_temp = ""; needs_builtins = false;
      fresh = (fun _ -> "_unused") } in
  ignore (Py_pass_scope.map_block_with collect collector program);
  let fresh base =
    let rec choose n =
      if Hashtbl.mem used n then choose (n ^ "_") else n in
    let name = choose base in Hashtbl.add used name (); name in
  let recursive = List.filter (fun n -> not (List.exists (List.mem n) mutual)) recursive in
  let program = mutual_block mutual fresh program in
  List.map (map_stmt recursive fresh) program
