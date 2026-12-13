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

let reject ~loc construct =
  Location.raise_errorf ~loc "not supported for --target python: %s" construct

(* Check before typing and optimization, including unused external declarations.
   Keep ordinary OCaml option operations distinct from JS null conversions. *)
let check ~loc name =
  match !Js_config.emit_target, name with
  | Javascript, ("#py_raw_expr" | "#py_raw_stmt") ->
      Location.raise_errorf ~loc "not supported for --target js: py.raw"
  | Python, ("#raw_expr" | "#raw_stmt") -> reject ~loc "mel.raw"
  | Python, ("#null" | "#undefined" | "#undefined_to_opt" | "#nullable_to_opt"
      | "#null_to_opt" | "#is_nullable" | "#typeof" | "#debugger"
      | "#unsafe_downgrade" | "#val_from_unnest_option" | "#fn_mk"
      | "#fn_method" | "#function_length" | "#apply" | "#apply1" | "#apply2"
      | "#apply3" | "#apply4" | "#apply5" | "#apply6" | "#apply7" | "#apply8"
      | "#run" | "#full_apply" | "#import" | "#obj_length"
      | "#unsafe_lt" | "#unsafe_gt" | "#unsafe_le" | "#unsafe_ge"
      | "#unsafe_eq" | "#unsafe_neq" | "%js_typeof" | "%debugger") -> reject ~loc name
  | _ -> ()

let check_name ~loc name =
  if !Js_config.emit_target = Python then
    match name with
    | "u" -> reject ~loc "[@u]"
    | "mel.module" | "mel.send" -> ()
    | _ when String.starts_with name ~prefix:"mel."
        && name <> "mel.internal.ffi" -> reject ~loc name
    | _ -> ()

let iterator =
  let value_description self (vd : Parsetree.value_description) =
    List.iter vd.pval_prim ~f:(check ~loc:vd.pval_loc);
    Ast_iterator.default_iterator.value_description self vd
  in
  let attribute self (a : Parsetree.attribute) =
    check_name ~loc:a.attr_loc a.attr_name.txt;
    Ast_iterator.default_iterator.attribute self a in
  let extension self ((name, _) as ext) =
    if !Js_config.emit_target = Python && String.starts_with name.Location.txt ~prefix:"mel."
    then reject ~loc:name.loc name.txt;
    Ast_iterator.default_iterator.extension self ext in
  {Ast_iterator.default_iterator with value_description; attribute; extension}

let structure ast = iterator.structure iterator ast; ast
let signature ast = iterator.signature iterator ast; ast


(* Declaration UIDs survive aliases, opens and signature inclusion. A local
   module named Js has the current unit's UID and is not a runtime declaration. *)
let js_unit name =
  name = "Js" || String.starts_with name ~prefix:"Js_"
  || name = "Melange__Js" || String.starts_with name ~prefix:"Melange__Js_"

(* Authenticate against the actual runtime signature, rather than reserving
   every compilation unit whose user-chosen name starts with Js_. *)
let is_runtime_js () =
  (* A persistent unit named Js may be supplied by the user's -I directory.
     Authenticate the runtime's JS-specific primitives and exported modules
     before trusting any of its declaration UIDs. *)
  let root = Path.Pident (Ident.create_persistent "Js") in
  try
    List.for_all ["typeof", "#typeof"; "null", "#null";
      "undefined", "#undefined"; "toOption", "#nullable_to_opt"]
      ~f:(fun (name, primitive) ->
        match (Env.find_value (Path.Pdot (root, name)) Env.empty).val_kind with
        | Val_prim p -> p.prim_name = primitive
        | _ -> false)
    && List.for_all ["Nullable"; "Null"; "Undefined"; "Json"; "Fn"; "Internal"]
      ~f:(fun name -> ignore (Env.find_module (Path.Pdot (root, name)) Env.empty); true)
  with Not_found | Env.Error _ -> false

let runtime_uids = lazy (
  let uids = Hashtbl.create 128 and modules = Hashtbl.create 32 in
  let add name uid = Hashtbl.replace uids ~key:uid ~data:name in
  let rec module_type prefix = function
    | Types.Mty_signature sg -> List.iter sg ~f:(function
        | Types.Sig_value (id, desc, _) -> add (prefix ^ "." ^ Ident.name id) desc.val_uid
        | Types.Sig_type (id, desc, _, _) -> add (prefix ^ "." ^ Ident.name id) desc.type_uid
        | Types.Sig_module (id, _, desc, _, _) -> module_type (prefix ^ "." ^ Ident.name id) desc.md_type
        | Types.Sig_modtype (_, desc, _) -> Option.iter desc.mtd_type ~f:(module_type prefix)
        | _ -> ())
    | Mty_alias path -> visit prefix path
    | Mty_functor (_, result) -> module_type prefix result
    | Mty_ident _ -> ()
  and visit prefix path =
    let name = Path.name path in
    if not (Hashtbl.mem modules name) then (
      Hashtbl.add modules ~key:name ~data:();
      try module_type prefix (Env.find_module path Env.empty).md_type with Not_found | Env.Error _ -> ()) in
  if is_runtime_js () then visit "Js" (Path.Pident (Ident.create_persistent "Js"));
  uids)

let js_uid uid =
  let candidate = match uid with
    | Types.Uid.Item {comp_unit; _} -> js_unit comp_unit
    | Compilation_unit name -> js_unit name
    | _ -> false in
  candidate && Hashtbl.mem (Lazy.force runtime_uids) uid

let js_type env path =
  try js_uid (Env.find_type path env).Types.type_uid with Not_found -> false

let lid_name lid = String.concat ~sep:"." (Longident.flatten lid)

let check_value ~check_ffi ~loc name (desc : Types.value_description) =
  if not (Py_js_ffi_shim.is_stdlib_primitive desc) then (
    if js_uid desc.val_uid then reject ~loc name;
    match desc.val_kind with
    | Val_prim p -> check ~loc p.prim_name; check_ffi ~loc p.prim_attrs
    | _ -> ())

let check_type_expr ~loc env ty =
  let seen = Hashtbl.create 16 and expanded_paths = Hashtbl.create 16 in
  let rec visit ty =
    let id = Types.get_id ty in
    if not (Hashtbl.mem seen id) then (
      Hashtbl.add seen ~key:id ~data:();
      (match Types.get_desc ty with
      | Tconstr (path, _, _) ->
          if js_type env path then reject ~loc (Path.name path);
          (* Inspect the definition rather than fully expanding its head:
             expand_head can itself loop on recursive abbreviations. A type
             definition is independent of its arguments, which are always
             inspected separately below. *)
          if not (Hashtbl.mem expanded_paths path) then (
            Hashtbl.add expanded_paths ~key:path ~data:();
            try Option.iter (Env.find_type path env).type_manifest ~f:visit
            with Not_found -> ())
      | _ -> ());
      Btype.iter_type_expr visit ty) in
  visit ty

(* The pin's private/unboxed-default fields are flags, not type expressions.
   Btype covers parameters (including constraints), manifests, constructor
   payloads, class parameters/new types, arrows, methods and instance fields. *)
let declaration_iterator ~loc env =
  {Btype.type_iterators_without_type_expr with
    it_type_expr = (fun _ ty -> check_type_expr ~loc env ty);
    it_path = (fun path -> if js_type env path then reject ~loc (Path.name path))}

let rec check_module_type ?(seen = []) ~check_ffi ~loc env = function
  | Types.Mty_signature sg -> check_signature ~seen ~check_ffi ~loc env sg
  | Mty_functor (param, result) ->
      (match param with Unit -> () | Named (_, arg) -> check_module_type ~seen ~check_ffi ~loc env arg);
      check_module_type ~seen ~check_ffi ~loc env result
  | (Mty_ident path | Mty_alias path) as mt ->
      let name = Path.name path in
      if not (List.mem name ~set:seen) then (
        let seen = name :: seen in
        try match mt with
        | Mty_ident _ -> Option.iter (Env.find_modtype path env).mtd_type
            ~f:(check_module_type ~seen ~check_ffi ~loc env)
        | _ ->
            let decl = Env.find_module path env in
            if not (Py_js_ffi_shim.is_stdlib_module decl) then
              check_module_type ~seen ~check_ffi ~loc env decl.md_type
        with Not_found | Env.Error _ -> ())
and check_signature ?(seen = []) ~check_ffi ~loc env sg =
  List.iter sg ~f:(function
    | Types.Sig_value (id, desc, _) ->
        if not (Py_js_ffi_shim.is_stdlib_signature_value (Ident.name id) desc) then
          check_value ~check_ffi ~loc (Ident.name id) desc;
        check_type_expr ~loc env desc.val_type
    | Sig_type (_, decl, _, _) ->
        if js_uid decl.type_uid then
          reject ~loc (Hashtbl.find (Lazy.force runtime_uids) decl.type_uid);
        let it = declaration_iterator ~loc env in
        it.it_type_declaration it decl
    | Sig_typext (_, ext, _, _) ->
        let it = declaration_iterator ~loc env in
        it.it_extension_constructor it ext
    | Sig_module (id, _, decl, _, _) ->
        if not (Py_js_ffi_shim.is_stdlib_signature_module (Ident.name id) decl) then
          check_module_type ~seen ~check_ffi ~loc env decl.md_type
    | Sig_modtype (_, decl, _) -> Option.iter decl.mtd_type ~f:(check_module_type ~seen ~check_ffi ~loc env)
    | Sig_class (_, decl, _, _) ->
        let it = declaration_iterator ~loc env in
        it.it_class_declaration it decl
    | Sig_class_type (_, decl, _, _) ->
        let it = declaration_iterator ~loc env in
        it.it_class_type_declaration it decl;
        it.it_type_declaration it decl.clty_hash_type)

let typed_iterator ~check_ffi =
  let python = !Js_config.emit_target = Python in
  let user_loc = ref Location.none in
  let valid loc = not loc.Location.loc_ghost && loc.loc_start.pos_cnum >= 0 in
  let located loc = if valid loc then loc else !user_loc in
  let at loc f =
    let previous = !user_loc in
    if valid loc then user_loc := loc;
    let result = f () in user_loc := previous; result in
  let expr self (e : Typedtree.expression) =
    at e.exp_loc (fun () ->
      (match e.exp_desc with
      | Texp_ident (_, lid, desc) when python ->
          check_value ~check_ffi ~loc:(located e.exp_loc) (lid_name lid.txt) desc
      | Texp_ident (_, _, {Types.val_kind = Val_prim p; _}) -> check ~loc:e.exp_loc p.prim_name
      | _ -> ());
      Tast_iterator.default_iterator.expr self e;
      if python then check_type_expr ~loc:(located e.exp_loc) e.exp_env e.exp_type) in
  let typ self (t : Typedtree.core_type) =
    (match t.ctyp_desc with
    | Ttyp_constr (path, lid, _) when python && js_type t.ctyp_env path ->
        reject ~loc:(located t.ctyp_loc) (lid_name lid.txt)
    | _ -> ());
    if python then check_type_expr ~loc:(located t.ctyp_loc) t.ctyp_env t.ctyp_type;
    Tast_iterator.default_iterator.typ self t in
  let type_declaration self (decl : Typedtree.type_declaration) =
    at decl.typ_loc (fun () -> Tast_iterator.default_iterator.type_declaration self decl) in
  let value_description self (vd : Typedtree.value_description) =
    at vd.val_loc (fun () -> Tast_iterator.default_iterator.value_description self vd) in
  let structure_item self (item : Typedtree.structure_item) =
    (match item.str_desc with
    | Tstr_include incl when python -> check_signature ~check_ffi ~loc:item.str_loc item.str_env incl.incl_type
    | _ -> ());
    Tast_iterator.default_iterator.structure_item self item in
  let signature_item self (item : Typedtree.signature_item) =
    (match item.sig_desc with
    | Tsig_include incl when python -> check_signature ~check_ffi ~loc:item.sig_loc item.sig_env incl.incl_type
    | _ -> ());
    Tast_iterator.default_iterator.signature_item self item in
  let module_type self (mt : Typedtree.module_type) =
    Tast_iterator.default_iterator.module_type self mt;
    if python then (match mt.mty_desc with
    | Tmty_alias _ -> () (* Validate published aliases after their source uses. *)
    | _ -> check_module_type ~check_ffi ~loc:mt.mty_loc mt.mty_env mt.mty_type) in
  {Tast_iterator.default_iterator with expr; typ; type_declaration; value_description;
    structure_item; signature_item; module_type}

let check_published ~check_ffi ~loc env sg =
  List.iter sg ~f:(fun item ->
    let declared = match item with
      | Types.Sig_value (_, desc, _) -> desc.val_loc
      | Sig_type (_, desc, _, _) -> desc.type_loc
      | Sig_typext (_, desc, _, _) -> desc.ext_loc
      | Sig_module (_, _, desc, _, _) -> desc.md_loc
      | Sig_modtype (_, desc, _) -> desc.mtd_loc
      | Sig_class (_, desc, _, _) -> desc.cty_loc
      | Sig_class_type (_, desc, _, _) -> desc.clty_loc in
    let loc = if not declared.loc_ghost && declared.loc_start.pos_cnum >= 0
      && declared.loc_start.pos_fname = loc.Location.loc_start.pos_fname
      then declared else loc in
    check_signature ~check_ffi ~loc env [item])

let typed_structure ~check_ffi ast =
  let iterator = typed_iterator ~check_ffi in
  iterator.structure iterator ast;
  if !Js_config.emit_target = Python then (
    List.iter ast.Typedtree.str_items ~f:(fun (item : Typedtree.structure_item) ->
      (* The per-item iterator above supplies the include's user location. *)
      match item.str_desc with
      | Tstr_primitive vd ->
          check_value ~check_ffi ~loc:vd.val_loc vd.val_name.txt vd.val_val
      | _ -> ());
    let loc = match ast.str_items with [] -> Location.none | item :: _ -> item.str_loc in
    check_published ~check_ffi ~loc ast.str_final_env ast.str_type);
  ast

let typed_signature ~check_ffi ast =
  if !Js_config.emit_target = Python then (
    let iterator = typed_iterator ~check_ffi in
    iterator.signature iterator ast;
    let loc = match ast.sig_items with [] -> Location.none | item :: _ -> item.sig_loc in
    check_published ~check_ffi ~loc ast.sig_final_env ast.sig_type);
  ast
