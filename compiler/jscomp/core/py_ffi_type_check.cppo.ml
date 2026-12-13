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

let check (v : Typedtree.value_description) =
  let module F = Melange_ffi.External_ffi_types in
  let env = v.val_desc.ctyp_env in
  let resolved t = Types.get_desc (Ctype.expand_head env t) in
  let unit_type t = match resolved t with
    | Tconstr (path, [], _) -> Path.same path Predef.path_unit
    | _ -> false in
  let rec arrows t = match resolved t with
    | Tarrow (_, arg, result, _) ->
        let args, result = arrows result in arg :: args, result
    | _ -> [], t in
  let args, result = arrows v.val_val.val_type in
  let attrs = match v.val_val.val_kind with
    | Val_prim p -> p.Primitive.prim_attrs | _ -> [] in
  List.iter attrs ~f:(fun a ->
    if a.Parsetree.attr_name.txt = "mel.internal.ffi" then
      match a.attr_payload with
      | PStr [{pstr_desc = Pstr_eval ({pexp_desc = Pexp_constant c; _}, _); _}] ->
          (match
#if OCAML_VERSION >= (5, 3, 0)
            c.pconst_desc
#else
            c
#endif
          with
          | Pconst_string (encoded, _, _) ->
              (match F.from_string encoded with
              | Ffi_mel (_, _, Python (_, spec)) ->
                  let op = match spec with
                    | Js_send _ -> Some "py.send" | Js_get _ -> Some "py.get"
                    | Js_set _ -> Some "py.set" | _ -> None in
                  Option.iter op ~f:(fun op ->
                    let fail msg = Location.raise_errorf ~loc:v.val_loc "%s: %s" op msg in
                    (match args with
                    | first :: _ when unit_type first -> fail "unit receiver is not supported"
                    | _ -> ());
                    if op = "py.set" && not (unit_type result) then
                      fail "expected receiver and value arguments with a unit result")
              | _ -> ())
          | _ -> ())
      | _ -> ())

let iterator =
  let value_description self v =
    check v;
    Tast_iterator.default_iterator.value_description self v
  in
  { Tast_iterator.default_iterator with value_description }

let structure ast = iterator.structure iterator ast
let signature ast = iterator.signature iterator ast
