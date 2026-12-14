(* SPDX-License-Identifier: LGPL-2.1-or-later AND MIT *)
(* Upstream Melange declarations: LGPL-2.1-or-later.
   Added Python Mt harness drivers and regressions: MIT. *)
(* Port of compiler/jscomp/test/tailcall_inline_test.ml; provenance in README.md. *)


let f () =
  let rec f acc n =
    if n > 0 then  f (acc+n) (n - 1)
    else acc in
  let len = 10 in
  let v = Array.make len 0 in
  for i = 0 to len - 1 do
    v.(i)<- f  0 i
  done;
  v


let suites = Mt.[
  "acc", (fun _ ->
    Eq(f(), [|0; 1; 3; 6; 10; 15; 21; 28; 36; 45|]));
  "array_to_list", (fun _ ->
    Eq([1;2;3], Array.to_list [|1;2;3|]))
]

;; Mt.from_pair_suites __MODULE__ suites

(* Added deep local accumulator regression; signed 32-bit sum wraps. *)
let deep n =
  let rec accumulate acc n =
    if n > 0 then accumulate (acc+n) (n-1) else acc
  in accumulate 0 n
let () = Mt.from_pair_suites __MODULE__ Mt.[
  "local_deep", (fun _ -> Eq(705082704, deep 100000));
]
