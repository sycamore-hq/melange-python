(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type immutable = { first : int; from : int }
let constant = { first = 3; from = 4 }
type inner = { mutable value : int }
type row = { from : int; mutable match_ : int; nested : inner; cell : int ref }
let () =
  print_endline (if constant.first + constant.from = 7 then "constant" else "FAIL");
  let nested = { value = 7 } in
  let cell = ref 8 in
  let r = opaque { from = 1; match_ = 2; nested; cell } in
  let r2 = { r with from = 9 } in
  print_endline (if r.from = 1 then "copy" else "FAIL");
  print_endline (if r2.from = 9 then "copy" else "FAIL");
  print_endline (if r != r2 then "copy" else "FAIL");
  r2.match_ <- 4;
  print_endline (if r.match_ = 2 then "mutable" else "FAIL");
  print_endline (if r2.match_ = 4 then "mutable" else "FAIL");
  r2.nested.value <- 10; r2.cell := 11;
  print_endline (if r.nested.value = 10 then "shared" else "FAIL");
  print_endline (if !(r.cell) = 11 then "shared" else "FAIL");
  print_endline (if r.nested == r2.nested then "identity" else "FAIL");
  print_endline (if r.cell == r2.cell then "identity" else "FAIL")
