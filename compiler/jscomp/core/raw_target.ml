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

open Import

let check ~loc name =
  match !Js_config.emit_target, name with
  | Javascript, ("#py_raw_expr" | "#py_raw_stmt") ->
      Location.raise_errorf ~loc "not supported for --target js: py.raw"
  | Python, ("#raw_expr" | "#raw_stmt") ->
      Location.raise_errorf ~loc "not supported for --target python: mel.raw"
  | _ -> ()

let iterator =
  let value_description self (vd : Parsetree.value_description) =
    List.iter vd.pval_prim ~f:(check ~loc:vd.pval_loc);
    Ast_iterator.default_iterator.value_description self vd
  in
  {Ast_iterator.default_iterator with value_description}

let structure ast = iterator.structure iterator ast; ast
let signature ast = iterator.signature iterator ast; ast

let typed_structure ast =
  let expr self (e : Typedtree.expression) =
    (match e.exp_desc with
    | Texp_ident (_, _, {Types.val_kind = Val_prim p; _}) ->
        check ~loc:e.exp_loc p.prim_name
    | _ -> ());
    Tast_iterator.default_iterator.expr self e
  in
  let iterator = {Tast_iterator.default_iterator with expr} in
  iterator.structure iterator ast;
  ast
