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
module F = Melange_ffi.External_ffi_types
module A = Melange_ffi.External_arg_spec

let is_ffi = function
  | "py.module" | "py.send" | "py.get" | "py.set" | "py.scope"
  | "mel.module" | "mel.send" -> true
  | _ -> false

let has_ffi attrs =
  Target_context.get ~loc:Location.none () = Python
  && List.exists ~f:(fun a -> is_ffi a.attr_name.txt) attrs

let identifier s =
  Python_identifier.valid s
  && not (List.mem s ~set:
    ["False"; "None"; "True"; "and"; "as"; "assert"; "async"; "await";
     "break"; "class"; "continue"; "def"; "del"; "elif"; "else"; "except";
     "finally"; "for"; "from"; "global"; "if"; "import"; "in"; "is";
     "lambda"; "nonlocal"; "not"; "or"; "pass"; "raise"; "return";
     "try"; "while"; "with"; "yield"])

let canonical = function
  | "mel.module" -> "py.module" | "mel.send" -> "py.send" | s -> s

(* Run before context-free JS handlers and attribute removal. *)
let check = object
  inherit Ast_traverse.iter as super
  method! expression e =
    (match e.pexp_desc with
    | Pexp_apply ({pexp_desc = Pexp_ident {txt = Lident (("##" | "#=") as op); _}; _}, _) ->
        Target_context.require_js ~loc:e.pexp_loc op
    | _ -> ());
    super#expression e
  method! extension (({ txt = name; loc }, _) as ext) =
    (match Target_context.get ~loc () with
    | Js when String.starts_with name ~prefix:"py." ->
        Location.raise_errorf ~loc "not supported for --target js: %s" name
    | Python when String.starts_with name ~prefix:"mel." ->
        Location.raise_errorf ~loc "not supported for --target python: %s" name
    | _ -> ());
    super#extension ext
  method! attribute a =
    let name = a.attr_name.txt in
    let loc = a.attr_loc in
    if name = "mel.internal.ffi" then (
      match Ast_payload.is_single_string a.attr_payload with
      | Some (encoded, _) ->
          (match Target_context.get ~loc (), F.from_string encoded with
          | Js, F.Ffi_mel (_, _, Python _) ->
              Location.raise_errorf ~loc "Python FFI is not supported for --target js"
          | _ -> ())
      | None -> ());
    (match Target_context.get ~loc () with
    | Python when name = "u" ->
        Location.raise_errorf ~loc "not supported for --target python: [@u]"
    | Js when String.starts_with name ~prefix:"py." ->
        Location.raise_errorf ~loc "not supported for --target js: %s" name
    | Python when String.starts_with name ~prefix:"py." && not (is_ffi name) ->
        Location.raise_errorf ~loc "not supported for --target python: %s" name
    | Python when String.starts_with name ~prefix:"mel."
        && name <> "mel.internal.ffi"
        && not (is_ffi name) ->
        Location.raise_errorf ~loc "not supported for --target python: %s" name
    | _ -> ());
    super#attribute a
end

let parse ~loc typ attrs ~pval_name ~prim_name =
  let fail name msg = Location.raise_errorf ~loc "%s: %s" name msg in
  let module_name = ref None and scopes = ref [] and operation = ref None in
  let string name a =
    match Ast_payload.is_single_string a.attr_payload with
    | Some (s, _) -> s
    | None -> fail name "expected a single string"
  in
  List.iter attrs ~f:(fun a ->
    let name = canonical a.attr_name.txt in
    if is_ffi a.attr_name.txt then (
      match name with
      | "py.module" ->
          let s = string name a in
          if not (List.for_all (String.split_on_char ~sep:'.' s) ~f:identifier)
          then fail name "expected a nonempty absolute dotted Python module path";
          (match !module_name with
          | Some old when old.F.External_module_name.bundle <> s -> fail name "conflicting attributes"
          | _ -> ());
          module_name := Some { F.External_module_name.bundle = s;
            module_bind_name = Phint_nothing }
      | "py.scope" ->
          let parts = match a.attr_payload with
            | PStr [{ pstr_desc = Pstr_eval ({ pexp_desc = Pexp_tuple xs; _ }, _); _ }] ->
                List.map xs ~f:(fun e -> match e.pexp_desc with
                  | Pexp_constant (Pconst_string (s, _, _)) -> s
                  | _ -> fail name "expected Python identifier strings")
            | _ -> [string name a]
          in
          if parts = [] || not (List.for_all parts ~f:identifier)
          then fail name "expected Python identifier components";
          if !scopes <> [] && !scopes <> parts then fail name "conflicting attributes";
          scopes := parts
      | _ ->
          (match a.attr_payload with PStr [] -> ()
           | _ -> fail name "does not expect a payload");
          if Option.is_some !operation && !operation <> Some name then fail name "conflicting receiver operations";
          operation := Some name));
  let name = if prim_name = "" then pval_name else prim_name in
  let diagnostic = Option.value !operation ~default:
    (if Option.is_some !module_name then "py.module" else "py.scope") in
  if not (identifier name) then fail diagnostic "expected a Python identifier member name";
  let rec arrows t = match t.ptyp_desc with
    | Ptyp_arrow (label, arg, result) ->
        let args, result = arrows result in ((label, arg) :: args, result)
    | _ -> [], t
  in
  let args, result = arrows typ in
  let unit_type t = match t.ptyp_desc with
    | Ptyp_constr ({ txt = Lident "unit"; _ }, []) -> true | _ -> false in
  (match !operation with
  | None -> ()
  | Some op ->
      if Option.is_some !module_name then fail op "cannot be combined with py.module";
      (* Operand counts and result types require resolved aliases. The typed
         finalizer validates them before publishing any primitive metadata. *)
      ());
  let specs = List.mapi args ~f:(fun i (label, ty) ->
    let arg_label = match label with
      | Nolabel -> A.Arg_label.Arg_empty
      | Labelled _ -> Arg_label
      | Optional _ -> Arg_optional in
    let operand = Option.is_some !operation && (i = 0 || !operation = Some "py.set") in
    let arg_type = if label = Nolabel && unit_type ty && not operand then A.Extern_unit else A.Nothing in
    { A.Param.arg_label; arg_type }) in
  let ffi : F.External_spec.t = match !operation with
    | Some "py.send" -> Js_send { name; variadic = false; self_idx = 0; new_ = false; scopes = !scopes }
    | Some "py.get" -> Js_get { name; scopes = !scopes }
    | Some "py.set" -> Js_set { name; scopes = !scopes }
    | _ when args = [] -> Js_var { name; external_module_name = !module_name; scopes = !scopes }
    | _ -> Js_call { name; external_module_name = !module_name; variadic = false; scopes = !scopes }
  in
  F.ffi_mel specs (if unit_type result then Return_replaced_with_unit else Return_identity)
    (Python (List.filter_map attrs ~f:(fun a ->
       if is_ffi a.attr_name.txt then Some a.attr_name.txt else None), ffi))
