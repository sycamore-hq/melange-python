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

let () = match Array.to_list Sys.argv with
  | [_; "--compare"; a; b] ->
      if read a <> read b then failwith "published FFI payloads differ";
      print_endline "published FFI payloads match"
  | [_; file] -> describe file
  | _ -> failwith "usage: ffi_payload_probe [--compare] CMI [CMI]"
