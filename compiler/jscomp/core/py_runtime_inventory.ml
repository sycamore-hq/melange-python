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


(* Internal Python-only Lambda census. Probe the actual conversion and lowering
   with inert operands; never maintain a second dispatcher name list. *)
module Lambda = Import.Lambda
module Printlambda = Import.Printlambda
module Location = Import.Location
module Rows = Set.Make (String)

let describe primitive arity loc =
  let args = List.init arity (fun _ -> Lambda.Lconst (Lambda.const_int 0)) in
  try
    let lam, _ = Lam_convert.convert Import.Ident.Set.empty
      (Lambda.Lprim (primitive, args, loc)) in
    let _, expression =
      Lam_compile_python.lower_expr (Lam_compile_python.create_context ()) lam in
    "implemented", Py_dump.expr expression
  with Location.Error _ -> "missing", "-"

let write path code =
  let rows = ref Rows.empty in
  let rec visit lambda =
    (match lambda with
    | Lambda.Lprim (primitive, args, loc) ->
        let kind, name = match primitive with
          | Lambda.Pccall description -> "Pccall", description.prim_name
          | _ ->
              let name = Printlambda.name_of_primitive primitive in
              let detail = Format.asprintf "%a" Printlambda.primitive primitive in
              let detailed =
                match primitive with
                | Lambda.Pmakearray _ | Pbswap16 | Pbbswap _
                | Pbintofint _ | Pintofbint _ | Pcvtbint _ | Pnegbint _
                | Paddbint _ | Psubbint _ | Pmulbint _ | Pdivbint _
                | Pmodbint _ | Pandbint _ | Porbint _ | Pxorbint _
                | Plslbint _ | Plsrbint _ | Pasrbint _ | Pbintcomp _
                | Pcompare_bints _ -> name ^ " (" ^ detail ^ ")"
                | _ -> name in
              "Lambda", detailed in
        (* Global loads do not need runtime dispatch; include other primitives
           separately without confusing them with Pccall names. *)
        let status, target =
          match primitive with
          | Lambda.Pccall _ -> describe primitive (List.length args) loc
          | Lambda.Pgetglobal _ | Lambda.Psetglobal _ -> "compiler-managed", "-"
          | Lambda.Pmakeblock _ -> "shape-dependent", "-"
          | _ -> describe primitive (List.length args) loc in
        rows := Rows.add (String.concat "\t" [kind; name; status; target]) !rows
    | _ -> ());
    Lambda.iter_head_constructor visit lambda
  in
  visit code;
  let channel = open_out path in
  Fun.protect ~finally:(fun () -> close_out channel)
    (fun () -> Rows.iter (fun row -> output_string channel (row ^ "\n")) !rows)
