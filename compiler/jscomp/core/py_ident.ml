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

(* Source names occupy separate namespaces from lowering and scope helpers.
   Exports are allocated first in source-name order, independent of stamps and
   traversal order. Locals always carry their unique compiler stamp. *)

module Ident = Import.Ident

let is_keyword = Py_keywords.is_keyword
let is_hard_keyword = Py_keywords.is_hard_keyword

let has_prefix prefix s =
  String.length s >= String.length prefix
  && String.sub s 0 (String.length prefix) = prefix

(* Python modules and SimpleNamespace expose data-model attributes that can
   override source fields or alter interpreter behavior. Escape the whole
   dunder namespace, including names Python may introduce in the future. *)
let is_dunder name =
  let n = String.length name in
  n >= 4 && has_prefix "__" name && String.sub name (n - 2) 2 = "__"

let is_reserved name =
  is_dunder name ||
  Py_keywords.is_binding_reserved name
  || has_prefix "caml_" name
  || has_prefix "_mel_" name
  || has_prefix "__melange_" name
  || List.mem name
       [ "curry"; "print_endline"; "melange_runtime"; "range"; "len"; "int"; "str";
         "float"; "bool"; "bytes"; "bytearray"; "list"; "tuple"; "dict";
         "set"; "object"; "isinstance"; "getattr"; "setattr"; "hasattr";
         "Exception"; "ImportError"; "AttributeError"; "ZeroDivisionError";
         "ValueError"; "TypeError"; "__import__"; "globals"; "locals";
         "print"; "abs"; "min"; "max"; "super"; "enumerate"; "zip";
         "iter"; "next"; "reversed"; "sorted"; "sum"; "all"; "any";
         "chr"; "ord"; "pow"; "round"; "repr"; "hash"; "id";
         "BaseException"; "RuntimeError"; "StopIteration"; "KeyError";
         "__name__"; "IndexError"; "OverflowError"; "NotImplementedError"; "CamlError" ]

let sanitize raw =
  let buf = Buffer.create (String.length raw) in
  String.iter (function
    | '\'' -> Buffer.add_string buf "_prime"
    | ('a' .. 'z' | 'A' .. 'Z' | '0' .. '9' | '_') as c ->
        Buffer.add_char buf c
    | c -> Buffer.add_string buf (Printf.sprintf "_x%02x_" (Char.code c))) raw;
  match Buffer.contents buf with
  | "" -> "empty"
  | s when s.[0] >= '0' && s.[0] <= '9' -> "n_" ^ s
  | s -> s

let export_base raw =
  let name = sanitize raw in
  (* Never allow source exports into compiler-owned namespaces. *)
  if is_dunder name || has_prefix "_mel_" name || has_prefix "__melange_" name then
    "source" ^ name
  else if is_reserved name then name ^ "_"
  else name

let local id =
  "_mel_local_" ^ string_of_int (Ident.stamp id) ^ "_"
  ^ sanitize (Ident.name id)

type t = (Ident.t * string) list

(* Reserve every preferred candidate so a collision cannot steal another
   export's preferred spelling. Suffix selection never depends on a stamp. *)
let create ~exports =
  let exports = List.sort (fun a b ->
      String.compare (Ident.name a) (Ident.name b)) exports in
  let bases = List.map (fun id -> export_base (Ident.name id)) exports in
  let used = ref bases in
  let allocated = ref [] in
  List.map (fun id ->
      let base = export_base (Ident.name id) in
      let rec choose candidate =
        if List.mem candidate !used then choose (candidate ^ "_") else candidate
      in
      let name =
        if List.mem base !allocated then choose (base ^ "_") else base
      in
      allocated := name :: !allocated;
      used := name :: !used;
      (id, name)) exports

let name names id =
  match List.find_opt (fun (export, _) -> Ident.same export id) names with
  | Some (_, name) -> name
  | None -> local id
