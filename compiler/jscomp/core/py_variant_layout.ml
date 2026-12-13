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

(* Check metadata before matching optimizations can erase constructor tests. *)
open Import

let reject ~loc modifier =
  Location.raise_errorf ~loc
    "melange-python: unsupported construct %s constructor layout modifier" modifier

let check_attributes ~loc attrs =
  List.iter attrs ~f:(fun { Parsetree.attr_name = {txt; _}; _ } ->
    if txt = "mel.as" || txt = "mel.tag" then reject ~loc txt)

let check_switch_names ~loc = function
  | None -> ()
  | Some {Lambda.consts; blocks} ->
      let check_constructor {Lambda.as_modifier; _} =
        match as_modifier with None -> () | Some _ -> reject ~loc "mel.as" in
      Array.iter consts ~f:check_constructor;
      Array.iter blocks ~f:(fun {Lambda.cstr_name; tag_name} ->
        check_constructor cstr_name;
        match tag_name with None -> () | Some _ -> reject ~loc "mel.tag")
