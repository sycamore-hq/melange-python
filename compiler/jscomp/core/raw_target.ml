(* Copyright (C) 2020 Hongbo Zhang, Authors of ReScript
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Lesser General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * In addition to the permissions granted to you by the LGPL, you may combine
 * or link a "work that uses the Library" with a publicly distributed version
 * of this file to produce a combined library or application, then distribute
 * that combined work under the terms of your choosing, with no requirement
 * to comply with the obligations normally placed on you by section 4 of the
 * LGPL version 3 (or the corresponding section of a later version of the LGPL
 * should you choose to use a later version).
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public License
 * along with this program; if not, write to the Free Software
 * Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA 02111-1307, USA. *)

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
