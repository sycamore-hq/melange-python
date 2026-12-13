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

(* temporary until M5 compiles Stdlib for Python *)

open Import

(* UIDs survive module aliases and module-type reexports. Authenticate before
   Lambda erases the declaration identity; operation shape is never authority. *)
let preserve_stdlib_primitives structure =
  let expr mapper expression =
    let expression = Tast_mapper.default.expr mapper expression in
    match expression.Typedtree.exp_desc with
    | Texp_ident (path, lid, ({Types.val_kind = Val_prim _; _} as desc)) ->
        let replacements =
          [ "string_of_int", "caml_m2_string_of_int", 1;
            "print_endline", "caml_m2_print_endline", 1;
            "nan", "caml_m2_float_nan", 0 ] in
        let replacement = List.find_opt replacements ~f:(fun (name, _, _) ->
          let stdlib_path = Path.Pdot
            (Path.Pident (Ident.create_persistent "Stdlib"), name) in
          let stdlib_desc = Env.find_value stdlib_path Env.empty in
          Types.Uid.equal desc.val_uid stdlib_desc.val_uid) in
        (match replacement with
        | Some (_, name, arity) ->
            let primitive = Primitive.simple ~name ~arity ~alloc:true in
            {expression with exp_desc = Texp_ident
                (path, lid, {desc with val_kind = Val_prim primitive})}
        | None -> expression)
    | _ -> expression
  in
  let mapper = {Tast_mapper.default with expr} in
  mapper.structure mapper structure
