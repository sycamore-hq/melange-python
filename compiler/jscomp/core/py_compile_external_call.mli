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

val imports : Lam_group.t list -> (string * string) list
val lower :
  loc:Location.t -> imports:(string * string) list ->
  Melange_ffi.External_ffi_types.External_spec.t ->
  Melange_ffi.External_arg_spec.Arg_label.t Melange_ffi.External_arg_spec.Param.t list ->
  Py.expr list -> Py.stmt list * Py.expr
