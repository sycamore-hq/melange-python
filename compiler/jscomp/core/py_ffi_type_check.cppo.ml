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
open Asttypes

module F = Melange_ffi.External_ffi_types
module A = Melange_ffi.External_arg_spec

let finalize env (value : Parsetree.value_description) ty =
  let resolved t = Types.get_desc (Ctype.expand_head env t) in
  let unit_type t = match resolved t with
    | Tconstr (path, [], _) -> Path.same path Predef.path_unit
    | _ -> false in
  let rec arrows ?limit t =
    if limit = Some 0 then [], t else
    match resolved t with
    | Tarrow (label, arg, result, _) ->
        let limit = Option.map limit ~f:(fun n -> n - 1) in
        let args, result = arrows ?limit result in (label, arg) :: args, result
    | _ -> [], t in
  let arity = ref None in
  let attrs = List.map value.pval_attributes ~f:(fun attr ->
    if attr.Parsetree.attr_name.txt <> "mel.internal.ffi" then attr else
    match attr.attr_payload with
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
            | Ffi_mel (_, _, Python (origins, spec)) ->
                let op, limit = match spec with
                  | Js_get _ -> Some "py.get", Some 1
                  | Js_set _ -> Some "py.set", Some 2
                  | Js_send _ -> Some "py.send", None
                  | _ -> None, None in
                let args, result = arrows ?limit ty in
                Option.iter op ~f:(fun op ->
                  let fail msg = Location.raise_errorf ~loc:value.pval_loc "%s: %s" op msg in
                  (match args with
                  | [] -> fail "expected a receiver argument"
                  | (_, first) :: _ when unit_type first -> fail "unit receiver is not supported"
                  | _ -> ());
                  if op = "py.set" && (List.length args <> 2 || not (unit_type result)) then
                    fail "expected receiver and value arguments with a unit result");
                let params = List.mapi args ~f:(fun i (label, arg) ->
                  let arg_label = match label with
                    | Nolabel -> A.Arg_label.Arg_empty
                    | Labelled _ -> Arg_label | Optional _ -> Arg_optional in
                  let operand = Option.is_some op && (i = 0 || op = Some "py.set") in
                  let arg_type = if label = Nolabel && not operand && unit_type arg
                    then A.Extern_unit else A.Nothing in
                  { A.Param.arg_label; arg_type }) in
                let spec = match spec, args with
                  | F.External_spec.Js_var {name; external_module_name; scopes}, _ :: _ ->
                      F.External_spec.Js_call {name; external_module_name; scopes; variadic = false}
                  | _ -> spec in
                let wrapper = if unit_type result then F.Return_replaced_with_unit
                  else F.Return_identity in
                let encoded = F.to_string (F.ffi_mel params wrapper (Python (origins, spec))) in
                arity := Some (List.length args);
                { attr with attr_payload = PStr [Ast_helper.Str.eval
                    (Ast_helper.Exp.constant (Ast_helper.Const.string encoded))] }
            | _ -> attr)
        | _ -> attr)
    | _ -> attr) in
  match !arity with
  | None -> value
  | Some arity ->
      let attrs = List.filter attrs ~f:(fun a -> a.Parsetree.attr_name.txt <> "internal.arity") in
      let arity_attr = Ast_helper.Attr.mk
        {txt = "internal.arity"; loc = value.pval_loc}
        (PStr [Ast_helper.Str.eval
          (Ast_helper.Exp.constant (Ast_helper.Const.int arity))]) in
      { value with pval_attributes = arity_attr :: attrs }

let install () =
  Typedecl.finalize_external := (fun env value ty ->
    if !Js_config.emit_target = Python then finalize env value ty else value)
