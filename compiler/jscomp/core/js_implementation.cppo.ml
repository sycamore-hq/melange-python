(***********************************************************************)
(*                                                                     *)
(*                                OCaml                                *)
(*                                                                     *)
(*            Xavier Leroy, projet Cristal, INRIA Rocquencourt         *)
(*                                                                     *)
(*  Copyright 2002 Institut National de Recherche en Informatique et   *)
(*  en Automatique.  All rights reserved.  This file is distributed    *)
(*  under the terms of the Q Public License version 1.0.               *)
(*                                                                     *)
(***********************************************************************)

module Compiler_ident = Ident

open Import

(* adapted by rescript from [driver/compile.ml] for convenience *)

(** TODO: improve efficiency
   given a path, calculate its module name
   Note that `ocamlc.opt -c aa.xx.mli` gives `aa.xx.cmi`
   we can not strip all extensions, otherwise
   we can not tell the difference between "x.cpp.ml"
   and "x.ml"
*)
let module_name =
  let capitalize_sub s len =
    let sub = Bytes.sub (Bytes.unsafe_of_string s) ~pos:0 ~len in
    if Bytes.length sub < 0 then invalid_arg "capitalize_sub"
    else (
      Bytes.set sub 0 (Char.uppercase_ascii (Bytes.get sub 0));
      Bytes.unsafe_to_string sub)
  in
  fun name ->
    let rec search_dot i name =
      if i < 0 then String.capitalize_ascii name
      else if String.unsafe_get name i = '.' then capitalize_sub name i
      else search_dot (i - 1) name
    in
    let name = Filename.basename name in
    let name_len = String.length name in
    search_dot (name_len - 1) name

let print_if_pipe ppf flag printer arg =
  if !flag then Format.fprintf ppf "%a@." printer arg;
  arg

let print_if ppf flag printer arg =
  if !flag then Format.fprintf ppf "%a@." printer arg

(*
let process_with_gentype filename =
  match !Bs_clflags.bs_gentype with
  | None -> ()
  | Some cmd ->
      let comm =
        cmd ^ " -mel-version " ^ Melange_version.version ^ " -cmt-add "
        ^ filename ^ ":" ^ !Location.input_name
      in
      if !Clflags.verbose then (
        prerr_string "+ ";
        prerr_endline comm;
        prerr_newline ());
      ignore (Sys.command comm)
*)

let output_prefix ?(f = Filename.remove_extension) name =
  match !Clflags.output_name with
  | None -> Filename.remove_extension name
  | Some oname -> f oname

(* Validate serialized declarations even when no PPX runs and optimization
   would erase an unused external. Legacy Stdlib specifications retain the M2
   compatibility path; other untagged JS specifications stay JS-only. *)
let ffi_target_mapper =
  let attribute mapper (attr : Parsetree.attribute) =
    if attr.attr_name.txt = "mel.internal.ffi" then (
      match attr.attr_payload with
      | PStr [{ pstr_desc = Pstr_eval ({ pexp_desc = Pexp_constant const; _ }, _); _ }] ->
          (match
#if OCAML_VERSION >= (5, 3, 0)
            const.pconst_desc
#else
            const
#endif
          with
          | Pconst_string (encoded, _, _) ->
              let module F = Melange_ffi.External_ffi_types in
              (match !Js_config.emit_target, F.from_string encoded with
              | Javascript, Ffi_mel (_, _, Python _) ->
                  Location.raise_errorf ~loc:attr.attr_loc
                    "Python FFI is not supported for --target js"
              | Python, Ffi_mel (_, _, Python _) -> ()
              | Python, (Ffi_mel _ | Ffi_obj_create _ | Ffi_inline_const _) ->
                  Location.raise_errorf ~loc:attr.attr_loc
                    "not supported for --target python: %s"
                    (match F.from_string encoded with
                    | Ffi_obj_create _ -> "Ffi_obj_create"
                    | Ffi_inline_const _ -> "mel.inline"
                    | _ -> "Pjs_call")
              | _ -> ())
          | _ -> ())
      | _ -> ());
    Ast_mapper.default_mapper.attribute mapper attr
  in
  let value_description self (vd : Parsetree.value_description) =
    if !Js_config.emit_target <> Python then
      Ast_mapper.default_mapper.value_description self vd
    else
    let attrs = List.map vd.pval_attributes ~f:(fun attr ->
      if attr.Parsetree.attr_name.txt = "mel.internal.ffi" then
        {attr with attr_loc = vd.pval_loc} else attr) in
    Ast_mapper.default_mapper.value_description self {vd with pval_attributes = attrs} in
  (* Normalize before typing/matching: the 64-bit host must not order nativeint
     patterns by their unwrapped hexadecimal values (e.g. 0xffffffffn). *)
  let nativeint_constant ~loc (constant : Parsetree.constant) =
    let desc =
#if OCAML_VERSION >= (5, 3, 0)
      constant.pconst_desc
#else
      constant
#endif
    in
    match desc with
    | Pconst_integer (s, Some 'n') when !Js_config.emit_target = Python ->
        (* Attribute payloads may not have passed the invariant visitor. *)
        let value =
          try Int32.of_string s
          with Failure _ -> Location.raise_errorf ~loc
            "Nativeint literal exceeds the signed 32-bit Python target range." in
        let desc = Parsetree.Pconst_integer (Int32.to_string value, Some 'n') in
#if OCAML_VERSION >= (5, 3, 0)
        {constant with pconst_desc = desc}
#else
        desc
#endif
    | _ -> constant in
  let expr self expr =
    let expr = Ast_mapper.default_mapper.expr self expr in
    match expr.pexp_desc with
    | Pexp_constant c -> {expr with pexp_desc = Pexp_constant (nativeint_constant ~loc:expr.pexp_loc c)}
    | _ -> expr in
  let pat self pat =
    let pat = Ast_mapper.default_mapper.pat self pat in
    match pat.ppat_desc with
    | Ppat_constant c -> {pat with ppat_desc = Ppat_constant (nativeint_constant ~loc:pat.ppat_loc c)}
    | _ -> pat in
  { Ast_mapper.default_mapper with attribute; value_description; expr; pat }

let check_ffi ~loc attrs =
  List.iter attrs ~f:(fun attr ->
    ignore (ffi_target_mapper.attribute ffi_target_mapper {attr with Parsetree.attr_loc = loc}))

let after_parsing_sig ppf fname ast =
  let ast = ffi_target_mapper.signature ffi_target_mapper ast in
  let outputprefix = output_prefix fname in
  if !Js_config.as_pp then (
    output_string stdout Config.ast_intf_magic_number;
    output_value stdout (!Location.input_name : string);
    output_value stdout ast);
  if !Js_config.syntax_only then Warnings.check_fatal ()
  else (
    Lam_compile_env.reset ();
    let initial_env = Initialization.Perfile.initial_env () in
#if OCAML_VERSION >= (5,3,0)
    let unit_info =
      Unit_info.make ~check_modname:false ~source_file:fname Intf outputprefix
    in
    Env.set_current_unit unit_info;
#elif OCAML_VERSION >= (5,2,0)
    let unit_info =
      Unit_info.make ~check_modname:false ~source_file:fname outputprefix
    in
#endif
#if OCAML_VERSION < (5,3,0)
    let modulename = module_name outputprefix in
    Env.set_unit_name modulename;
#endif
    Py_ffi_type_check.install ();
    let tsg = Typemod.type_interface initial_env ast
      |> Raw_target.typed_signature ~check_ffi in
    if !Clflags.dump_typedtree then
      Format.fprintf ppf "%a@." Printtyped.interface tsg;
    let sg = tsg.sig_type in
    if !Clflags.print_types then
      Printtyp.wrap_printing_env ~error:false initial_env (fun () ->
          Format.fprintf Format.std_formatter "%a@."
            (Printtyp.printed_signature !Location.input_name)
            sg);
#if OCAML_VERSION >= (5, 3, 0)
    ignore (Includemod.signatures initial_env ~mark:true sg sg);
#else
    ignore (Includemod.signatures initial_env ~mark:Mark_both sg sg);
#endif
    Typecore.force_delayed_checks ();
    Warnings.check_fatal ();
    if not !Clflags.print_types then
      let sg =
        let alerts = Builtin_attributes.alerts_of_sig
#if OCAML_VERSION >= (5,3,0)
          ~mark:true
#endif
          ast in
        Env.save_signature ~alerts tsg.Typedtree.sig_type
#if OCAML_VERSION >= (5,2,0)
          (Unit_info.cmi unit_info)
#else
          modulename
          (Artifact_extension.append_extension outputprefix Cmi)
#endif
      in
#if OCAML_VERSION >= (5,2,0)
      Typemod.save_signature unit_info tsg initial_env sg
#else
      Typemod.save_signature modulename tsg outputprefix !Location.input_name
        initial_env sg
#endif
  )
(* process_with_gentype *)
(* (Artifact_extension.append_extension outputprefix Cmti) *)

let interface ~parser ppf fname =
  Initialization.Perfile.init_path ();
  parser fname
  |> Cmd_ppx_apply.apply_rewriters ~restore:false ~tool_name:Js_config.tool_name
       Mli
  |> Raw_target.signature
  |> Builtin_ast_mapper.rewrite_signature
  |> print_if_pipe ppf Clflags.dump_parsetree Printast.interface
  |> print_if_pipe ppf Clflags.dump_source Pprintast.signature
  |> after_parsing_sig ppf fname

let all_module_alias (ast : Parsetree.structure) =
  List.for_all
    ~f:(fun { Parsetree.pstr_desc; _ } ->
      match pstr_desc with
      | Pstr_module { pmb_expr = { pmod_desc = Pmod_ident _; _ }; _ } -> true
      | Pstr_attribute _ -> true
      | Pstr_eval _ | Pstr_value _ | Pstr_primitive _ | Pstr_type _
      | Pstr_typext _ | Pstr_exception _ | Pstr_module _ | Pstr_recmodule _
      | Pstr_modtype _ | Pstr_open _ | Pstr_class _ | Pstr_class_type _
      | Pstr_include _ | Pstr_extension _ ->
          false)
    ast

let no_export (rest : Parsetree.structure) : Parsetree.structure =
  match rest with
  | head :: _ ->
      let loc = head.pstr_loc in
      Ast_helper.
        [
          Str.include_ ~loc
            (Incl.mk ~loc
               (Mod.constraint_ ~loc (Mod.structure ~loc rest)
                  (Mty.signature ~loc [])));
        ]
  | _ -> rest

let after_parsing_impl ppf fname (ast : Parsetree.structure) =
  let ast = ffi_target_mapper.structure ffi_target_mapper ast in
  let outputprefix = output_prefix fname in
  let sourceintf = Filename.remove_extension fname ^ !Config.interface_suffix in
  Js_config.all_module_aliases :=
    (not (Sys.file_exists sourceintf)) && all_module_alias ast;
  let ast = if !Js_config.no_export then no_export ast else ast in
  if !Js_config.as_pp then (
    output_string stdout Config.ast_impl_magic_number;
    output_value stdout (!Location.input_name : string);
    output_value stdout ast);
  if !Js_config.syntax_only then Warnings.check_fatal ()
  else (
    let modulename = module_name outputprefix in
    Lam_compile_env.reset ();
    let env = Initialization.Perfile.initial_env () in
#if OCAML_VERSION >= (5,3,0)
    let unit_info =
      Unit_info.make ~check_modname:false ~source_file:fname Impl outputprefix
    in
    Env.set_current_unit unit_info;
#elif OCAML_VERSION >= (5,2,0)
    let unit_info =
      Unit_info.make ~check_modname:false ~source_file:fname outputprefix
    in
#endif
#if OCAML_VERSION < (5,3,0)
    Env.set_unit_name modulename;
#endif
    Py_ffi_type_check.install ();
    Typemod.validate_implementation := (fun structure ->
      if !Js_config.emit_target = Python then
        ignore (Raw_target.typed_structure ~check_ffi structure));
    let ({ Typedtree.structure = typedtree; coercion; _ } as implementation) =
#if OCAML_VERSION >= (5,2,0)
      Typemod.type_implementation unit_info env ast
#else
      Typemod.type_implementation fname outputprefix modulename env ast
#endif
    in
    let typedtree =
      if !Js_config.emit_target = Python then (
        (* Reject before Lambda optimization can erase unused recursive modules. *)
        let structure_item iterator item =
          (match item.Typedtree.str_desc with
          | Tstr_recmodule _ ->
              Location.raise_errorf ~loc:item.str_loc
                "melange-python: unsupported construct recursive modules (module rec)"
          | _ -> ());
          Tast_iterator.default_iterator.structure_item iterator item
        in
        let iterator = {Tast_iterator.default_iterator with structure_item} in
        iterator.structure iterator typedtree;
        typedtree)
      else typedtree
    in
    let typedtree = if !Js_config.emit_target = Python then typedtree
      else Raw_target.typed_structure ~check_ffi typedtree in
    let typedtree_coercion = (typedtree, coercion) in
    print_if ppf Clflags.dump_typedtree Printtyped.implementation_with_coercion
      implementation;
    if !Clflags.print_types || !Js_config.cmi_only then Warnings.check_fatal ()
    else
      (* XXX(anmonteiro): important that we get package_info after
         processing, as `[@@@config {flags = [| ... |]}]` could have added to
         package specs. *)
      let package_info = Js_packages_state.get_packages_info () in
      let js_program =
        let required_globals = ref [] in
        let lambda =
          let program =
            Translmod.transl_implementation modulename typedtree_coercion
          in
          if !Js_config.emit_target = Python then
            required_globals := Compiler_ident.Set.elements program.required_globals;
          if !Js_config.emit_target = Python then
            (match Sys.getenv_opt "MELANGE_INTERNAL_RUNTIME_PRIMS" with
            | Some path ->
                Py_runtime_inventory.write path program.code;
                (* Inventory is deliberately before simplification and codegen. *)
                exit 0
            | None -> ());
          Lambda_simplif.simplify_lambda program.code
          |> print_if_pipe ppf Clflags.dump_rawlambda Printlambda.lambda
        in
        let emission_prefix =
          if !Js_config.emit_target = Python && !Clflags.output_name = None then
            Filename.concat (Filename.dirname outputprefix) (module_name outputprefix)
          else outputprefix
        in
        Lam_compile_main.compile
          ?metadata_name:(if !Js_config.emit_target = Python then Some (module_name fname) else None)
          ~typing_env:typedtree.str_final_env
          ~signature:implementation.signature
          ~required_globals:!required_globals ~package_info emission_prefix lambda
      in
      if not !Js_config.cmj_only then
        Lam_compile_main.lambda_as_module ~package_info js_program outputprefix
  )
  (* process_with_gentype (Artifact_extension.append_extension outputprefix Cmt) *)

let implementation ~parser ppf fname =
  Initialization.Perfile.init_path ();
  parser fname
  |> Cmd_ppx_apply.apply_rewriters ~restore:false ~tool_name:Js_config.tool_name
       Ml
  |> Raw_target.structure
  |> Builtin_ast_mapper.rewrite_structure
  |> print_if_pipe ppf Clflags.dump_parsetree Printast.implementation
  |> print_if_pipe ppf Clflags.dump_source Pprintast.structure
  |> after_parsing_impl ppf fname

let implementation_cmj _ppf fname =
  (* this is needed because the path is used to find other modules path *)
  Initialization.Perfile.init_path ();
  let cmj = Js_cmj_format.from_file fname in
  (* NOTE(anmonteiro): If we're generating JS from a `.cmj`, we take the
     resulting JS extension from the `-o FILENAME.EXT1.EXT2` argument. In this
     case, we need to make sure we're removing all the extensions from the
     output prefix. *)
  let output_prefix =
    output_prefix ~f:Filename.chop_all_extensions_maybe fname
  in
  Lam_compile_main.lambda_as_module ~package_info:cmj.package_spec
    cmj.delayed_program output_prefix
