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
let stdlib_replacement (desc : Types.value_description) =
  let replacements =
    [ "string_of_int", "caml_m2_string_of_int", 1;
      "print_endline", "caml_m2_print_endline", 1;
      "nan", "caml_m2_float_nan", 0 ] in
  let replacement = try List.find_opt replacements ~f:(fun (name, _, _) ->
    let stdlib_path = Path.Pdot
      (Path.Pident (Ident.create_persistent "Stdlib"), name) in
    let stdlib_desc = Env.find_value stdlib_path Env.empty in
    Types.Uid.equal desc.val_uid stdlib_desc.val_uid)
    with Not_found | Env.Error _ -> None in
  replacement

(* Whole Stdlib signatures are transported by existing module aliases. This
   authenticates metadata only; expression lowering still uses the three-entry
   shim above and never authorizes another callable by its erased FFI shape. *)
let is_stdlib_signature_value name (desc : Types.value_description) =
  try
    let path = Path.Pdot (Path.Pident (Ident.create_persistent "Stdlib"), name) in
    Types.Uid.equal desc.val_uid (Env.find_value path Env.empty).val_uid
  with Not_found | Env.Error _ -> false

let is_stdlib_signature_module name (desc : Types.module_declaration) =
  try
    let path = Path.Pdot (Path.Pident (Ident.create_persistent "Stdlib"), name) in
    Types.Uid.equal desc.md_uid (Env.find_module path Env.empty).md_uid
  with Not_found | Env.Error _ -> false

let is_stdlib_module (desc : Types.module_declaration) =
  try
    let path = Path.Pident (Ident.create_persistent "Stdlib") in
    Types.Uid.equal desc.md_uid (Env.find_module path Env.empty).md_uid
  with Not_found | Env.Error _ -> false

let is_stdlib_primitive desc = Option.is_some (stdlib_replacement desc)

let preserve_stdlib_primitives structure =
  let expr mapper expression =
    let expression = Tast_mapper.default.expr mapper expression in
    match expression.Typedtree.exp_desc with
    | Texp_ident (path, lid, ({Types.val_kind = Val_prim _; _} as desc)) ->
        let replacement = stdlib_replacement desc in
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
