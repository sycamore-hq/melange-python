(* Copyright (C) 2020 Hongbo Zhang, Authors of ReScript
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

open Import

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
    ~doc:" Select the raw-code target (js or python)";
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
