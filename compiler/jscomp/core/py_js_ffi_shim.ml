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

module Ffi = Melange_ffi.External_ffi_types.External_spec

let is_console_log = function
  | Ffi.Js_call { name = "log"; scopes; _ }
  | Ffi.Js_send { name = "log"; scopes; _ } ->
      List.exists scopes ~f:(fun scope -> scope = "console")
  | _ -> false

(* The pinned Stdlib exports NaN through Number.NaN. Recognize only this
   scalar constant, until M5 supplies the Python Stdlib. *)
let is_float_nan = function
  | Ffi.Js_var { name = "NaN"; external_module_name = None;
                 scopes = ["Number"] } -> true
  | _ -> false

(* String FFI specs erase the source type: Stdlib.string_of_int and
   Js.String.make have identical grouped Lam specs. Preserve the resolved
   Stdlib origin before Lambda translation instead of recognizing String. *)
let preserve_stdlib_string_of_int structure =
  let expr mapper expression =
    let expression = Tast_mapper.default.expr mapper expression in
    match expression.Typedtree.exp_desc with
    | Texp_ident (path, lid, ({Types.val_kind = Val_prim primitive; _} as desc))
        when primitive.prim_name = "String" ->
        let path = Env.normalize_value_path None expression.exp_env path in
        (* A separate interface can hide the module alias path, while
           [module type of Stdlib] retains the original value declaration UID.
           Compare that declaration identity rather than accepting String FFI
           specs (which are shared with unsupported Js.String.make). *)
        let stdlib_path = Path.Pdot
            (Path.Pident (Ident.create_persistent "Stdlib"), "string_of_int") in
        let stdlib_desc = Env.find_value stdlib_path Env.empty in
        if Types.Uid.equal desc.val_uid stdlib_desc.val_uid then
          let primitive = Primitive.simple ~name:"caml_m2_string_of_int"
              ~arity:1 ~alloc:true in
          {expression with exp_desc = Texp_ident
              (path, lid, {desc with val_kind = Val_prim primitive})}
        else expression
    | _ -> expression
  in
  let mapper = {Tast_mapper.default with expr} in
  mapper.structure mapper structure
