(* SPDX-License-Identifier: LGPL-2.1-or-later AND MIT *)
(* Upstream Melange declarations: LGPL-2.1-or-later.
   Added Python Mt harness drivers and regressions: MIT. *)
(* Port of compiler/jscomp/test/test_simple_tailcall.ml; provenance in README.md. *)
let rec length acc x =
  match x with
  | [] -> acc
  | _ :: tl -> length (acc + 1) tl
(* Preserve the first, wholly tail-recursive length before upstream shadows it. *)
let tail_length = length

let rec tailcall x = tailcall x

let rec non_length x =
  match x with
  | [] -> 0
  | _ :: tl -> 1 + non_length tl

let rec length acc x =
  match x with
  | [] -> acc
  | x :: y :: tl ->
      1 + length (acc + 1) tl
  | _ :: tl -> length (acc + 1) tl

(* Added Mt harness driver: upstream only defines functions. *)
let rec build n acc = if n = 0 then acc else build (n - 1) (n :: acc)
let () = Mt.from_pair_suites __MODULE__ Mt.[
  "length_deep", (fun _ -> Eq(100001, tail_length 0 (build 100001 [])));
  "mixed_length", (fun _ -> Eq(3, length 0 [1;2;3]));
  "non_length", (fun _ -> Eq(3, non_length [1;2;3]));
]
