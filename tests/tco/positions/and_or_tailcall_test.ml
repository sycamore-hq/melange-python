(* SPDX-License-Identifier: MIT *)
(* Port of compiler/jscomp/test/and_or_tailcall_test.ml; provenance in README.md. *)
let rec f b x n =
  if n > 100000 then false
  else b && f b x (n + 1)


let rec or_f b x n =
  if n > 100000 then false
  else b || or_f b x (n + 1)



let suites = Mt.[
    (* becareful inlining will defeat the test purpose here *)
    "and_tail", (fun _ -> Eq(false, f true 1 0 ));
    "or_tail", (fun _ -> Eq(false, or_f false 1 0 ));
]

;; Mt.from_pair_suites __MODULE__ suites

(* Added mutual right-operand and short-circuit regressions. *)
let rec mutual_and n = n = 0 || (n > 0 && mutual_and_next (n - 1))
and mutual_and_next n = n = 0 || (n > 0 && mutual_and (n - 1))
let rec mutual_or n = n <> 0 && (n < 0 || mutual_or_next (n - 1))
and mutual_or_next n = n <> 0 && (n < 0 || mutual_or (n - 1))
let touched = ref 0
let touch () = incr touched; true
let () = Mt.from_pair_suites __MODULE__ Mt.[
  "mutual_and", (fun _ -> Eq(true, mutual_and 100001));
  "mutual_or", (fun _ -> Eq(false, mutual_or 100001));
  "short_circuit", (fun _ ->
    let a = false && touch () in
    let b = true || touch () in Eq((false, true, 0), (a, b, !touched)));
  "self_short_circuit", (fun _ -> Eq((false, true), (f false 1 0, or_f true 1 0)));
]
