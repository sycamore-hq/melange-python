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

(* SPDX-License-Identifier: LGPL-2.1-or-later *)

(* Classification over the exact grouped Lam consumed by Python lowering.
   No mutation or rewriting of Lam takes place here. *)
type reason = Singleton | Non_function | Non_tail_call | Arity_mismatch | Value_use

type member = {
  id : Ident.t;
  arity : int;
  binding : Lam.t;
  mutable outside_direct_calls : bool;
}

type group = { members : member list; reasons : reason list }

let reason_name = function
  | Singleton -> "singleton"
  | Non_function -> "non-function binding"
  | Non_tail_call -> "non-tail call"
  | Arity_mismatch -> "arity mismatch"
  | Value_use -> "intra-group value use or closure capture"

let eligible group = group.reasons = []

let children visit lam = ignore (Lam.inner_map lam (fun child -> visit child; child))

let classify ~exports groups =
  let found = ref [] in
  let add depth bindings =
    match bindings with
    | [] -> ()
    | first :: rest ->
        let clusters = Lam_scc.scc_bindings ~python:true (first :: rest) in
        List.iter (fun cluster ->
          let cluster = Import.Nonempty_list.to_list cluster in
          let members = List.map (fun (id, binding) ->
            let arity = match binding with Lam.Lfunction fn -> fn.arity | _ -> -1 in
            {id; arity; binding; outside_direct_calls =
              List.exists (Ident.same id) exports}) cluster in
          found := (members, depth) :: !found) (Import.Nonempty_list.to_list clusters)
  in
  let rec discover depth lam =
    match lam with
    | Lam.Lletrec (bindings, _) -> add depth bindings; children (discover depth) lam
    | Lam.Lfunction fn -> discover (depth + 1) fn.body
    | _ -> children (discover depth) lam
  in
  List.iter (function
    | Lam_group.Recursive bindings -> add 0 bindings; List.iter (fun (_, e) -> discover 0 e) bindings
    | Lam_group.Single (_, _, e) | Lam_group.Nop e -> discover 0 e) groups;
  let all = List.rev !found in
  List.map (fun (members, binding_depth) ->
    let reasons = ref [] in
    let reject reason = if not (List.mem reason !reasons) then reasons := reason :: !reasons in
    if List.length members < 2 then reject Singleton;
    let lookup id = List.find_opt (fun m -> Ident.same id m.id) members in
    (* Internal value references cannot become dispatch edges. External value
       references are safe provided the later pass retains callable wrappers. *)
    let rec visit ~internal ~nested ~tail lam =
      let non_tail = visit ~internal ~nested ~tail:false in
      match lam with
      | Lam.Lvar id | Lam.Lmutvar id ->
          (match lookup id with None -> () | Some m ->
            m.outside_direct_calls <- true;
            if internal then reject Value_use)
      | Lam.Lapply {ap_func = Lam.Lvar id; ap_args; _} ->
          (match lookup id with
          | None -> ()
          | Some m ->
              if nested then (m.outside_direct_calls <- true; if internal then reject Value_use);
              if internal then (
                if not tail then reject Non_tail_call;
                if List.length ap_args <> m.arity then (
                  m.outside_direct_calls <- true; reject Arity_mismatch)));
          List.iter non_tail ap_args
      | Lam.Lfunction fn -> visit ~internal ~nested:true ~tail:false fn.body
      | Lam.Lifthenelse (c, a, b) ->
          non_tail c; visit ~internal ~nested ~tail a; visit ~internal ~nested ~tail b
      | Lam.Llet (_, _, rhs, body) | Lam.Lmutlet (_, rhs, body)
      | Lam.Lsequence (rhs, body) -> non_tail rhs; visit ~internal ~nested ~tail body
      | Lam.Lletrec (bindings, body) ->
          List.iter (fun (_, e) -> non_tail e) bindings;
          visit ~internal ~nested ~tail body
      | Lam.Lswitch (arg, sw) ->
          non_tail arg;
          List.iter (fun (_, e) -> visit ~internal ~nested ~tail e) (sw.sw_consts @ sw.sw_blocks);
          Option.iter (visit ~internal ~nested ~tail) sw.sw_failaction
      | Lam.Lstringswitch (arg, cases, default) ->
          non_tail arg;
          List.iter (fun (_, e) -> visit ~internal ~nested ~tail e) cases;
          Option.iter (visit ~internal ~nested ~tail) default
      | Lam.Lstaticcatch (body, _, handler) ->
          visit ~internal ~nested ~tail body; visit ~internal ~nested ~tail handler
      | Lam.Ltrywith (body, _, handler) ->
          non_tail body; visit ~internal ~nested ~tail handler
      | Lam.Lprim {primitive = (Psequand | Psequor); args = [a; b]; _} ->
          non_tail a; visit ~internal ~nested ~tail b
      | Lam.Lifused (_, body) -> visit ~internal ~nested ~tail body
      | _ -> children non_tail lam
    in
    List.iter (fun m -> match m.binding with
      | Lam.Lfunction fn -> visit ~internal:true ~nested:false ~tail:true fn.body
      | _ ->
          reject Non_function;
          visit ~internal:true ~nested:false ~tail:false m.binding) members;
    (* Scan the whole unit for wrapper needs, skipping the definitions whose
       bodies were already checked with their proper internal context. *)
    (* Closure depth is relative to this SCC's definition, so an enclosing
       function does not turn ordinary local calls into captures. *)
    let rec outside depth lam =
      if List.exists (fun m -> m.binding == lam) members then ()
      else match lam with
      | Lam.Lvar id | Lam.Lmutvar id ->
          Option.iter (fun m -> m.outside_direct_calls <- true) (lookup id)
      | Lam.Lapply {ap_func = Lam.Lvar id; ap_args; _} ->
          Option.iter (fun m ->
            if depth > binding_depth || List.length ap_args <> m.arity then
              m.outside_direct_calls <- true) (lookup id);
          List.iter (outside depth) ap_args
      | Lam.Lfunction fn -> outside (depth + 1) fn.body
      | _ -> children (outside depth) lam
    in
    List.iter (function
      | Lam_group.Recursive bindings -> List.iter (fun (_, e) -> outside 0 e) bindings
      | Lam_group.Single (_, _, e) | Lam_group.Nop e -> outside 0 e) groups;
    {members; reasons = List.sort_uniq compare !reasons}) all

let debug groups =
  if Sys.getenv_opt "MELPY_DEBUG_TCO" = Some "1" then
    List.iteri (fun index group ->
      let members = String.concat ", " (List.map (fun m ->
        Printf.sprintf "%s/%d" (Ident.name m.id) m.arity) group.members) in
      let uses = String.concat ", " (List.filter_map (fun m ->
        if m.outside_direct_calls then Some (Ident.name m.id) else None) group.members) in
      let status = if eligible group then "eligible mutual tail-call group" else
        "ineligible: " ^ String.concat ", " (List.map reason_name group.reasons) in
      Format.eprintf "TCO group %d [%s]: %s; outside-direct-calls=[%s]@."
        (index + 1) members status uses) groups
