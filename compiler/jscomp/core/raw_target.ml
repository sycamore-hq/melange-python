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

let reject ~loc construct =
  Location.raise_errorf ~loc "not supported for --target python: %s" construct

(* Check before typing and optimization, including unused external declarations.
   Keep ordinary OCaml option operations distinct from JS null conversions. *)
let check ~loc name =
  match !Js_config.emit_target, name with
  | Javascript, ("#py_raw_expr" | "#py_raw_stmt") ->
      Location.raise_errorf ~loc "not supported for --target js: py.raw"
  | Python, ("#raw_expr" | "#raw_stmt") -> reject ~loc "mel.raw"
  | Python, ("#null" | "#undefined" | "#undefined_to_opt" | "#nullable_to_opt"
      | "#null_to_opt" | "#is_nullable" | "#typeof" | "#debugger"
      | "#unsafe_downgrade" | "#val_from_unnest_option" | "#fn_mk"
      | "#fn_method" | "#function_length" | "#apply" | "#apply1" | "#apply2"
      | "#apply3" | "#apply4" | "#apply5" | "#apply6" | "#apply7" | "#apply8"
      | "#run" | "#full_apply" | "#import" | "#obj_length"
      | "#unsafe_lt" | "#unsafe_gt" | "#unsafe_le" | "#unsafe_ge"
      | "#unsafe_eq" | "#unsafe_neq" | "%js_typeof" | "%debugger") -> reject ~loc name
  | _ -> ()

let check_name ~loc name =
  if !Js_config.emit_target = Python then
    match name with
    | "mel.module" | "mel.send" -> ()
    | _ when String.starts_with name ~prefix:"mel."
        && name <> "mel.internal.ffi" -> reject ~loc name
    | _ -> ()

let rec check_type_name ~loc = function
  | Longident.Ldot (Lident "Js", (("null" | "undefined" | "nullable") as name)) ->
      if !Js_config.emit_target = Python then reject ~loc ("Js." ^ name)
  | Ldot (parent, _) -> check_type_name ~loc parent
  | _ -> ()

let iterator =
  let value_description self (vd : Parsetree.value_description) =
    List.iter vd.pval_prim ~f:(check ~loc:vd.pval_loc);
    Ast_iterator.default_iterator.value_description self vd
  in
  let attribute self (a : Parsetree.attribute) =
    check_name ~loc:a.attr_loc a.attr_name.txt;
    Ast_iterator.default_iterator.attribute self a in
  let typ self (t : Parsetree.core_type) =
    (match t.ptyp_desc with
    | Ptyp_constr (name, _) -> check_type_name ~loc:name.loc name.txt
    | _ -> ());
    Ast_iterator.default_iterator.typ self t in
  let expr self (e : Parsetree.expression) =
    (match e.pexp_desc with
    | Pexp_ident {txt = Ldot (Lident "Js", (("null" | "undefined" | "typeof") as name)); _}
        when !Js_config.emit_target = Python -> reject ~loc:e.pexp_loc ("Js." ^ name)
    | _ -> ());
    Ast_iterator.default_iterator.expr self e in
  {Ast_iterator.default_iterator with value_description; attribute; typ; expr}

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
