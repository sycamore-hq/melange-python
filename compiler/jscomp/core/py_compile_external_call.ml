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

(* All OCaml operands are evaluated before this foreign operation boundary. *)
module F = Melange_ffi.External_ffi_types
module A = Melange_ffi.External_arg_spec

let imports groups =
  let paths = ref [] in
  let rec visit lam =
    (match lam with
    | Lam.Lprim {primitive = Pjs_call {ffi = Python (_, (Js_call {external_module_name = Some m; _} | Js_var {external_module_name = Some m; _})); _}; _} ->
        paths := m.bundle :: !paths
    | _ -> ());
    ignore (Lam.inner_map lam (fun child -> visit child; child)) in
  List.iter (function
    | Lam_group.Single (_, _, rhs) | Nop rhs -> visit rhs
    | Recursive bindings -> List.iter (fun (_, rhs) -> visit rhs) bindings) groups;
  List.sort_uniq String.compare !paths
  |> List.mapi (fun i path -> path, "_mel_py_" ^ string_of_int i)

let lower ~loc ~imports spec params values =
  let fail () = Location.raise_errorf ~loc
    "not supported for --target python: external specification" in
  (* Dot syntax normalizes Unicode identifiers. Runtime attribute helpers
     preserve the exact string and cannot be shadowed by source bindings. *)
  let ascii name = String.for_all (fun c -> Char.code c < 128) name in
  let attr root name =
    if ascii name then Py.Attr (root, name)
    else Py.Runtime ("caml_ffi.get_attribute", [root; Py.Str name]) in
  let attrs root scopes name =
    List.fold_left attr root (scopes @ [name]) in
  let target module_ scopes name = match module_ with
    | Some m -> attrs (Py.Name (List.assoc m.F.External_module_name.bundle imports)) scopes name
    | None -> (match scopes with
      | first :: rest ->
          let root = if ascii first then Py.Name first else
            Py.Runtime ("caml_ffi.global_value", [Py.Runtime ("globals", []); Py.Str first]) in
          attrs root rest name
      | [] -> fail ()) in
  (* Receiver and setter operands share optional conversion with call
     arguments, but are never erased as unit call placeholders. *)
  let operand p value =
    match p.A.Param.arg_type, p.arg_label with
    | (A.Nothing | A.Extern_unit), A.Arg_label.Arg_optional ->
        Py.IfExp {
          test = Py.Compare (Py.Is, value, Py.Runtime ("caml_option.none", []));
          body = Py.Unit;
          orelse = Py.Runtime ("caml_option.val_from_option", [value])}
    | (A.Nothing | A.Extern_unit), _ -> value
    | _ -> fail () in
  let convert params values =
    List.map2 (fun p value ->
      match p.A.Param.arg_type, p.arg_label with
      | A.Extern_unit, A.Arg_label.Arg_empty -> None
      | _ -> Some (operand p value)) params values
    |> List.filter_map Fun.id in
  match spec, values, params with
  | F.External_spec.Js_call {name; external_module_name; scopes; variadic = false}, _, _ ->
      [], Py.Call (target external_module_name scopes name, convert params values)
  | Js_var {name; external_module_name; scopes}, [], [] ->
      [], target external_module_name scopes name
  | Js_send {name; scopes; self_idx = 0; variadic = false; new_ = false}, recv :: args, receiver :: params ->
      [], Py.Call (attrs (operand receiver recv) scopes name, convert params args)
  | Js_get {name; scopes}, [recv], [receiver] ->
      [], attrs (operand receiver recv) scopes name
  | Js_set {name; scopes}, [recv; value], [receiver; assigned] ->
      let recv = operand receiver recv in
      let value = operand assigned value in
      let parent = List.fold_left attr recv scopes in
      let assignment = if ascii name then Py.Set (Py.TargetAttr (parent, name), value)
        else Py.Expr (Py.Runtime ("caml_ffi.set_attribute", [parent; Py.Str name; value])) in
      [assignment], Py.Unit
  | _ -> fail ()
