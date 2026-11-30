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

(* Lower grouped Lam to Python.
   M1 knows constants, lets, sequences, module blocks, and the
   `console.log` external that Melange's Stdlib uses for [print_endline]. *)

open Import

let prefer_loc primary fallback =
  if Location.is_none primary then fallback else primary

let rec find_loc lam =
  match lam with
  | Lam.Lvar _ | Lam.Lmutvar _ | Lam.Lglobal_module _ | Lam.Lconst _ ->
      Location.none
  | Lam.Lprim { loc; _ } -> loc
  | Lam.Lapply { ap_info = { ap_loc; _ }; _ } -> ap_loc
  | Lam.Lsend (_, _, _, _, loc) -> loc
  | Lam.Lfunction { body; _ } | Lam.Lifused (_, body) -> find_loc body
  | Lam.Llet (_, _, rhs, body)
  | Lam.Lmutlet (_, rhs, body)
  | Lam.Lsequence (rhs, body)
  | Lam.Lwhile (rhs, body)
  | Lam.Ltrywith (rhs, _, body)
  | Lam.Lstaticcatch (rhs, _, body) ->
      prefer_loc (find_loc rhs) (find_loc body)
  | Lam.Lifthenelse (cond, then_, else_) ->
      prefer_loc (find_loc cond) (prefer_loc (find_loc then_) (find_loc else_))
  | Lam.Lfor (_, start, stop, _, body) ->
      prefer_loc (find_loc start)
        (prefer_loc (find_loc stop) (find_loc body))
  | Lam.Lassign (_, rhs) -> find_loc rhs
  | Lam.Lletrec (bindings, body) ->
      let binding_loc =
        List.fold_left bindings ~init:Location.none ~f:(fun loc (_, rhs) ->
            prefer_loc loc (find_loc rhs))
      in
      prefer_loc binding_loc (find_loc body)
  | Lam.Lswitch (scrut, _) | Lam.Lstringswitch (scrut, _, _) -> find_loc scrut
  | Lam.Lstaticraise (_, args) ->
      List.fold_left args ~init:Location.none ~f:(fun loc arg ->
          prefer_loc loc (find_loc arg))

let construct_name = function
  | Lam.Lvar _ -> "Lvar"
  | Lam.Lmutvar _ -> "Lmutvar"
  | Lam.Lglobal_module _ -> "Lglobal_module"
  | Lam.Lconst _ -> "Lconst"
  | Lam.Lapply _ -> "Lapply"
  | Lam.Lfunction _ -> "Lfunction"
  | Lam.Llet _ -> "Llet"
  | Lam.Lmutlet _ -> "Lmutlet"
  | Lam.Lletrec _ -> "Lletrec"
  | Lam.Lprim _ -> "Lprim"
  | Lam.Lswitch _ -> "Lswitch"
  | Lam.Lstringswitch _ -> "Lstringswitch"
  | Lam.Lstaticraise _ -> "Lstaticraise"
  | Lam.Lstaticcatch _ -> "Lstaticcatch"
  | Lam.Ltrywith _ -> "Ltrywith"
  | Lam.Lifthenelse _ -> "Lifthenelse"
  | Lam.Lsequence _ -> "Lsequence"
  | Lam.Lwhile _ -> "Lwhile"
  | Lam.Lfor _ -> "Lfor"
  | Lam.Lassign _ -> "Lassign"
  | Lam.Lsend _ -> "Lsend"
  | Lam.Lifused _ -> "Lifused"

let first_word text =
  let length = String.length text in
  let rec stop i =
    if i = length || text.[i] = ' ' || text.[i] = '\n' then i else stop (i + 1)
  in
  let n = stop 0 in
  if n = 0 then "primitive" else String.sub text ~pos:0 ~len:n

let primitive_name primitive =
  match primitive with
  | Lam_primitive.Pmakeblock (_, _, Asttypes.Mutable) -> "makemutable"
  | Lam_primitive.Pmakeblock (_, _, Asttypes.Immutable) -> "makeblock"
  | other ->
      let buf = Buffer.create 48 in
      let fmt = Format.formatter_of_buffer buf in
      Lam_print.primitive fmt other;
      Format.pp_print_flush fmt ();
      first_word (Buffer.contents buf)

let unsupported_at loc name =
  Location.raise_errorf ~loc "melange-python: unsupported construct %s" name

let unsupported lam = unsupported_at (find_loc lam) (construct_name lam)

let unsupported_prim ~loc primitive =
  unsupported_at loc (primitive_name primitive)

let py_ident id =
  let raw = Ident.name id ^ "_" ^ string_of_int (Ident.stamp id) in
  let buf = Buffer.create (String.length raw) in
  String.iter raw ~f:(fun c ->
      match c with
      | 'a' .. 'z' | 'A' .. 'Z' | '0' .. '9' | '_' -> Buffer.add_char buf c
      | _ -> Buffer.add_char buf '_');
  match Buffer.contents buf with
  | "" -> "mel_id"
  | s when s.[0] >= '0' && s.[0] <= '9' -> "_" ^ s
  | s -> s

let effect_of expr =
  match expr with
  | Py.Call _ | Py.Runtime _ -> [ Py.Expr expr ]
  | _ -> []

let const = function
  | Lam.Constant.Const_string { s; _ } | Lam.Constant.Const_pointer s -> Py.Str s
  | Lam.Constant.Const_int { i; _ } -> Py.Int (Int32.to_int i)
  | Lam.Constant.Const_char c -> Py.Int (Char.code c)
  | Lam.Constant.Const_float lit -> Py.Num lit
  | Lam.Constant.Const_int64 i -> Py.Num (Int64.to_string i)
  | Lam.Constant.Const_js_true -> Py.Bool true
  | Lam.Constant.Const_js_false -> Py.Bool false
  | Lam.Constant.Const_js_null
  | Lam.Constant.Const_js_undefined _
  | Lam.Constant.Const_module_alias
  | Lam.Constant.Const_block _
  | Lam.Constant.Const_float_array _
  | Lam.Constant.Const_some _ ->
      Py.Unit

let rec lower_expr lam =
  match lam with
  | Lam.Lvar id | Lam.Lmutvar id -> ([], Py.Name (py_ident id))
  | Lam.Lglobal_module _ -> ([], Py.Unit)
  | Lam.Lconst constant -> ([], const constant)
  | Lam.Llet (_, id, rhs, body) -> bind id rhs body
  | Lam.Lmutlet (id, rhs, body) -> bind id rhs body
  | Lam.Lsequence (first, second) ->
      let pre, first_expr = lower_expr first in
      let post, second_expr = lower_expr second in
      (pre @ effect_of first_expr @ post, second_expr)
  | Lam.Lifused (_, body) -> lower_expr body
  | Lam.Lprim { primitive; args; loc } -> lower_prim ~loc primitive args
  | Lam.Lapply _ | Lam.Lfunction _ | Lam.Lletrec _ | Lam.Lswitch _
  | Lam.Lstringswitch _ | Lam.Lstaticraise _ | Lam.Lstaticcatch _
  | Lam.Ltrywith _ | Lam.Lifthenelse _ | Lam.Lwhile _ | Lam.Lfor _
  | Lam.Lassign _ | Lam.Lsend _ ->
      unsupported lam

and bind id rhs body =
  let pre, rhs_expr = lower_expr rhs in
  let post, body_expr = lower_expr body in
  if Lam_hit.hit_variable id body then
    (pre @ [ Py.Assign (py_ident id, rhs_expr) ] @ post, body_expr)
  else (pre @ effect_of rhs_expr @ post, body_expr)

and lower_args args =
  match args with
  | [] -> ([], [])
  | arg :: rest ->
      let stmts, expr = lower_expr arg in
      let rest_stmts, rest_exprs = lower_args rest in
      (stmts @ rest_stmts, expr :: rest_exprs)

and lower_prim ~loc primitive args =
  match primitive with
  | Lam_primitive.Pjs_call { ffi; _ } when Py_js_ffi_shim.is_console_log ffi ->
      let stmts, exprs = lower_args args in
      (stmts, Py.Runtime ("print_endline", exprs))
  | Lam_primitive.Pccall { prim_name = "log" } ->
      let stmts, exprs = lower_args args in
      (stmts, Py.Runtime ("print_endline", exprs))
  | _ -> unsupported_prim ~loc primitive

let lower_stmts lam =
  let stmts, expr = lower_expr lam in
  stmts @ effect_of expr

let lower_group = function
  | Lam_group.Nop lam -> lower_stmts lam
  | Lam_group.Single (_, id, rhs) ->
      let stmts, expr = lower_expr rhs in
      stmts @ [ Py.Assign (py_ident id, expr) ]
  | Lam_group.Recursive _ ->
      unsupported_at Location.none "Lletrec"

let dump_groups groups =
  match Sys.getenv_opt "MELPY_DUMP_LAM" with
  | Some "1" ->
      List.iter groups ~f:(fun group ->
          Format.eprintf "%a@." Lam_group.pp_group group)
  | _ -> ()

let emit ~output_prefix groups =
  dump_groups groups;
  let program = List.concat (List.map groups ~f:lower_group) in
  let program = Py_pass_scope.apply program in
  let program = Py_pass_tco.apply program in
  if not !Clflags.dont_write_files then
    Py_dump.write (output_prefix ^ ".py") program
