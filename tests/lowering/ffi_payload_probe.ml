(* Copyright (C) 2026 Nathan Sculli. SPDX-License-Identifier: MIT *)
module F = Melange_ffi.External_ffi_types
module A = Melange_ffi.External_arg_spec
open A.Arg_label

let read path =
  let cmi = Cmi_format.read_cmi path in
  let desc = List.find_map (function
    | Types.Sig_value (_, {val_kind = Val_prim p; _}, _) -> Some p
    | _ -> None) cmi.cmi_sign |> Option.get in
  let encoded = List.find_map (fun a ->
    match a.Parsetree.attr_name.txt, a.attr_payload with
    | "mel.internal.ffi", PStr [{pstr_desc = Pstr_eval
        ({pexp_desc = Pexp_constant {pconst_desc = Pconst_string (s, _, _); _}; _}, _); _}] -> Some s
    | _ -> None) desc.prim_attrs |> Option.get in
  desc.prim_arity, encoded

let describe file =
  let arity, encoded = read file in
  match F.from_string encoded with
  | Ffi_mel (params, wrapper, Python (_, spec)) ->
      let params = match params with
        | Params p -> p | Param_number n -> List.init n (fun _ -> A.dummy) in
      let params = List.map (fun p ->
        let label = match p.A.Param.arg_label with
          | Arg_empty -> "" | Arg_label -> "label:" | Arg_optional -> "optional:" in
        label ^ (match p.arg_type with Extern_unit -> "erased-unit" | Nothing -> "value" | _ -> "unexpected")) params in
      let result = match wrapper with Return_replaced_with_unit -> "unit" | Return_identity -> "identity" | _ -> "unexpected" in
      let operation = match spec with Js_var _ -> "value" | Js_call _ -> "call"
        | Js_get _ -> "get" | Js_set _ -> "set" | Js_send _ -> "send" | _ -> "unexpected" in
      Printf.printf "arity=%d params=[%s] result=%s operation=%s\n"
        arity (String.concat "," params) result operation
  | _ -> failwith "missing Python provenance"

(* Main leaves generated JS FFI attributes at Location.none. Construct that
   legacy policy independently of the driver, to check CMI compatibility. *)
let legacy_js_cmi input output =
  let cmi = Cmi_format.read_cmi input in
  let found = ref false in
  let signature = List.map (function
    | Types.Sig_value (id, ({val_kind = Val_prim p; _} as desc), visibility) as item ->
        let changed = List.exists (fun attr ->
          if attr.Parsetree.attr_name.txt <> "mel.internal.ffi" then false else (
            found := true; attr.attr_loc <> Location.none)) p.prim_attrs in
        if not changed then item else
        let attrs = List.map (fun attr ->
          if attr.Parsetree.attr_name.txt = "mel.internal.ffi" then
            {attr with attr_loc = Location.none} else attr) p.prim_attrs in
        let names = if p.prim_native_name = "" then [p.prim_name]
          else [p.prim_name; p.prim_native_name] in
        let decl = Ast_helper.Val.mk ~attrs ~prim:names
          {txt = Ident.name id; loc = desc.val_loc} (Ast_helper.Typ.any ()) in
        let primitive = Primitive.parse_declaration decl
          ~native_repr_args:p.prim_native_repr_args ~native_repr_res:p.prim_native_repr_res in
        Types.Sig_value (id, {desc with val_kind = Val_prim primitive}, visibility)
    | item -> item) cmi.cmi_sign in
  if not !found then failwith "missing JS FFI attribute";
  let crcs = List.filter (fun (name, _) -> name <> cmi.cmi_name) cmi.cmi_crcs in
  ignore (Cmi_format.create_cmi output {cmi with cmi_sign = signature; cmi_crcs = crcs})

let () = match Array.to_list Sys.argv with
  | [_; "--legacy-js-cmi"; input; output] -> legacy_js_cmi input output
  | [_; "--compare"; a; b] ->
      if read a <> read b then failwith "published FFI payloads differ";
      print_endline "published FFI payloads match"
  | [_; file] -> describe file
  | _ -> failwith "usage: ffi_payload_probe [--compare] CMI [CMI]"
