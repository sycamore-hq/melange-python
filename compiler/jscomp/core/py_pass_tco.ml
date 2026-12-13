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

(* Rewrite self tail calls to assignments inside `while True`.
   Mutual recursion is left for a later milestone. *)

let temps args =
  let rec loop i acc = function
    | [] -> List.rev acc
    | arg :: rest ->
        loop (i + 1) ((Printf.sprintf "_tco_%d" i, arg) :: acc) rest
  in
  loop 0 [] args

let rec rewrite_tail ~self ~params stmts =
  match List.rev stmts with
  | Py.Return (Py.Call (Py.Name name, args)) :: rev_prefix
    when name = self && List.length args = List.length params ->
      let prefix = List.rev rev_prefix in
      let temps = temps args in
      let binds = List.map (fun (tmp, arg) -> Py.Assign (tmp, arg)) temps in
      let sets =
        List.map2
          (fun param (tmp, _) -> Py.Assign (param, Py.Name tmp))
          params temps
      in
      (prefix @ binds @ sets, true)
  | Py.If (cond, then_, else_) :: rev_prefix ->
      let then_, then_hit = rewrite_tail ~self ~params then_ in
      let else_, else_hit = rewrite_tail ~self ~params else_ in
      ( List.rev rev_prefix @ [ Py.If (cond, then_, else_) ],
        then_hit || else_hit )
  | _ -> (stmts, false)

(* A loop reuses one Python frame, whereas a recursive call allocates fresh
   closure cells. Conservatively retain recursion if a nested closure contains
   any name reference: it may observe a parameter or a local rebound by the
   loop. Count shadowed names as well, avoiding an unsound partial free-variable
   analysis. Constant closures do not capture anything and remain safe. *)
let rec closure_expr nested = function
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
  | Py.Expr _ | Py.Return _ | Py.Pass | Py.Break | Py.Continue | Py.Raise _ -> false

let maybe_loop name params body =
  if List.mem name params || List.exists (binds_stmt name) body
     || List.exists (closure_stmt false) body then body
  else
    match rewrite_tail ~self:name ~params body with
    | body, true -> [ Py.While { test = Py.Bool true; body } ]
    | body, false -> body

let rec map_stmt = function
  | Py.Function { name; params; body } ->
      let body = List.map map_stmt body in
      Py.Function { name; params; body = maybe_loop name params body }
  | Py.If (cond, then_, else_) ->
      Py.If (cond, List.map map_stmt then_, List.map map_stmt else_)
  | Py.For { target; iter; body } ->
      Py.For { target; iter; body = List.map map_stmt body }
  | Py.While { test; body } -> Py.While { test; body = List.map map_stmt body }
  (* Never rewrite returns across try: handlers/finally must observe the
     original call and its exceptions before returning to the caller. *)
  | Py.Try { body; handlers; orelse; finalbody } ->
      Py.Try
        {
          body = List.map map_stmt body;
          handlers =
            List.map
              (fun (h : Py.handler) ->
                { h with body = List.map map_stmt h.body })
              handlers;
          orelse = Option.map (List.map map_stmt) orelse;
          finalbody = Option.map (List.map map_stmt) finalbody;
        }
  | ( Py.Assign _ | Py.Set _ | Py.AugAssign _ | Py.Expr _ | Py.Return _
    | Py.Pass | Py.Break | Py.Continue | Py.Raise _ | Py.Import _
    | Py.ImportFrom _ | Py.Global _ | Py.Nonlocal _ ) as stmt ->
      stmt

let apply program = List.map map_stmt program
