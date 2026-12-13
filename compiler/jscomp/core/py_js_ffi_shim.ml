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

(* Pinned Stdlib.string_of_int is a String FFI call after inlining. *)
let is_string_of_int = function
  | Ffi.Js_call { name = "String"; scopes = []; external_module_name = None; _ } -> true
  | _ -> false
