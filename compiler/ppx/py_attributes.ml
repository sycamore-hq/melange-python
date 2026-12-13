(* Copyright (C) 2026 Nathan Sculli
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
module F = Melange_ffi.External_ffi_types
module A = Melange_ffi.External_arg_spec

let is_ffi = function
  | "py.module" | "py.send" | "py.get" | "py.set" | "py.scope"
  | "mel.module" | "mel.send" -> true
  | _ -> false

let has_ffi attrs =
  Ppx_target.get ~loc:Location.none () = Python
  && List.exists ~f:(fun a -> is_ffi a.attr_name.txt) attrs

let identifier s =
  let first = function 'a'..'z' | 'A'..'Z' | '_' -> true | _ -> false in
  let rest c = first c || (c >= '0' && c <= '9') in
  String.length s > 0 && first s.[0] && String.for_all s ~f:rest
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
  method! extension (({ txt = name; loc }, _) as ext) =
    (match Ppx_target.get ~loc () with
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
          (match Ppx_target.get ~loc (), F.from_string encoded with
          | Js, F.Ffi_mel (_, _, Python _) ->
              Location.raise_errorf ~loc "Python FFI is not supported for --target js"
          | _ -> ())
      | None -> ());
    (match Ppx_target.get ~loc () with
    | Js when String.starts_with name ~prefix:"py." ->
        Location.raise_errorf ~loc "not supported for --target js: %s" name
    | Python when String.starts_with name ~prefix:"py." && not (is_ffi name) ->
        Location.raise_errorf ~loc "not supported for --target python: %s" name
    | Python when String.starts_with name ~prefix:"mel."
        && not (String.starts_with name ~prefix:"mel.internal.")
        && name <> "mel.config" && not (is_ffi name) ->
        Location.raise_errorf ~loc "not supported for --target python: %s" name
    | _ -> ());
    super#attribute a
end

let parse ~loc typ attrs ~pval_name ~prim_name =
  let fail name msg = Location.raise_errorf ~loc "%s: %s" name msg in
  let seen = Hashtbl.create 5 in
  let module_name = ref None and scopes = ref [] and operation = ref None in
  let string name a =
    match Ast_payload.is_single_string a.attr_payload with
    | Some (s, _) -> s
    | None -> fail name "expected a single string"
  in
  List.iter attrs ~f:(fun a ->
    let name = canonical a.attr_name.txt in
    if is_ffi a.attr_name.txt then (
      if Hashtbl.mem seen name then fail name "duplicate attribute";
      Hashtbl.add seen ~key:name ~data:();
      match name with
      | "py.module" ->
          let s = string name a in
          if not (List.for_all (String.split_on_char ~sep:'.' s) ~f:identifier)
          then fail name "expected a nonempty absolute dotted Python module path";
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
          scopes := parts
      | _ ->
          (match a.attr_payload with PStr [] -> ()
           | _ -> fail name "does not expect a payload");
          if Option.is_some !operation then fail name "conflicting receiver operations";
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
      (match args with
      | [] -> fail op "expected a receiver argument"
      | (_, t) :: _ when unit_type t -> fail op "unit receiver is not supported"
      | _ -> ());
      if op = "py.get" && List.length args <> 1 then fail op "expected exactly one receiver argument";
      if op = "py.set" && (List.length args <> 2 || not (unit_type result))
      then fail op "expected receiver and value arguments with a unit result");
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
