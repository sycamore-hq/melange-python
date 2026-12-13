(* SPDX-License-Identifier: MIT *)
let a = Sys.opaque_identity (ref 0)
let b = Sys.opaque_identity (ref 0)
let alias = Sys.opaque_identity a
let make offset = Sys.opaque_identity (fun x -> x + offset)
let f = make 1
let g = make 1
let f_alias = Sys.opaque_identity f
let n = Sys.opaque_identity 1000 + 1
let same_n = Sys.opaque_identity 1001
let other_n = Sys.opaque_identity 1000
let () =
  if a == b then print_endline "wrong" else print_endline "distinct refs";
  if a != b then print_endline "unequal refs" else print_endline "wrong";
  if a == alias then print_endline "aliased refs" else print_endline "wrong";
  if a != alias then print_endline "wrong" else print_endline "equal alias";
  if n == same_n then print_endline "equal integers" else print_endline "wrong";
  if n != same_n then print_endline "wrong" else print_endline "not unequal integers";
  if other_n == same_n then print_endline "wrong" else print_endline "distinct integers";
  if other_n != same_n then print_endline "unequal integers" else print_endline "wrong";
  if f == f_alias then print_endline "same closure" else print_endline "wrong";
  if f != f_alias then print_endline "wrong" else print_endline "equal closure alias";
  if f == g then print_endline "wrong" else print_endline "distinct closures";
  if f != g then print_endline "unequal closures" else print_endline "wrong"
