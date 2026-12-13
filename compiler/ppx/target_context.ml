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
let resolved = ref "js"
let context = ref None

let check ~loc name =
  (match !explicit, !context with
  | Some a, Some b when a <> b ->
      Location.raise_errorf ~loc
        "PPX target mismatch: --target %s conflicts with compiler target %s" a b
  | _ -> ());
  match !resolved, name with
  | "python", "mel.raw" ->
      Location.raise_errorf ~loc "not supported for --target python: mel.raw"
  | "js", "py.raw" ->
      Location.raise_errorf ~loc "not supported for --target js: py.raw"
  | _ -> ()

let iterator = object
  inherit Ast_traverse.iter as super
  method! extension ((name, _) as ext) =
    check ~loc:name.loc name.txt;
    super#extension ext
end

let () =
  Driver.add_arg "--target"
    (Arg.Symbol (["js"; "python"], fun s -> explicit := Some s))
    ~doc:" Select the PPX target (js or python)";
  Driver.Cookies.add_simple_handler "melange.target" Ast_pattern.(estring __)
    ~f:(fun target ->
      context := target;
      resolved := Option.value ~default:(Option.value ~default:"js" !explicit) target)

let structure str =
  let loc = match str with [] -> Location.none | x :: _ -> x.pstr_loc in
  check ~loc "";
  iterator#structure str;
  str

let signature sg =
  let loc = match sg with [] -> Location.none | x :: _ -> x.psig_loc in
  check ~loc "";
  iterator#signature sg;
  sg

let get ~loc () =
  check ~loc "";
  if !resolved = "python" then Python else Js

let require_js ~loc name =
  match get ~loc () with
  | Js -> ()
  | Python -> Location.raise_errorf ~loc "not supported for --target python: %s" name
