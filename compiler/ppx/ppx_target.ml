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

type t = Js | Python
let explicit = ref None
let context = ref None
let parse = function
  | "js" | "javascript" -> Js
  | "python" -> Python
  | s -> raise (Arg.Bad ("invalid --target " ^ s ^ " (expected js or python)"))

let get ~loc () =
  match !explicit, !context with
  | Some a, Some b when a <> b ->
      Location.raise_errorf ~loc "PPX target mismatch: explicit --target conflicts with compiler context"
  | Some a, _ | _, Some a -> a
  | None, None -> Js

let () =
  Driver.add_arg "--target" (String (fun s -> explicit := Some (parse s)))
    ~doc:"{js|python} Select the FFI target";
  Driver.Cookies.add_simple_handler "melange.target" Ast_pattern.(estring __)
    ~f:(fun value -> context := Option.map ~f:parse value)

let require_js ~loc name =
  match get ~loc () with
  | Js -> ()
  | Python -> Location.raise_errorf ~loc "not supported for --target python: %s" name
