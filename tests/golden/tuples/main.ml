(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let pair x = (x, x + 1)
let sum (a,b) = a + b
let () =
  let a,b = opaque (1,2) in
  print_endline (if a + b = 3 then "pair" else "FAIL");
  let a,b,c = opaque (3,4,5) in
  print_endline (if a + b + c = 12 then "triple" else "FAIL");
  let (a,b),c = opaque ((6,7),8) in
  print_endline (if a + b + c = 21 then "nested" else "FAIL");
  print_endline (if sum (opaque (pair 10)) = 21 then "function" else "FAIL")
