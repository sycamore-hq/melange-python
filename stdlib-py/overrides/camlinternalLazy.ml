(* Copyright (C) 2017 Hongbo Zhang, Authors of ReScript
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

(* Runtime force primitives cache values/exceptions and raise Undefined on
   recursive forcing. indirect is identity in the single-domain subset. *)
type 'a t = 'a lazy_t
exception Undefined
external force_lazy_block : 'a lazy_t -> 'a = "caml_lazy_force"
external force_val_lazy_block : 'a lazy_t -> 'a = "caml_lazy_force_val"
external force : 'a lazy_t -> 'a = "caml_lazy_force"
external force_val : 'a lazy_t -> 'a = "caml_lazy_force_val"
external is_val : 'a lazy_t -> bool = "caml_lazy_is_val"
let indirect value = value

external register_undefined : exn -> unit = "caml_lazy_register_undefined"
let () = register_undefined Undefined
