(* SPDX-License-Identifier: MIT *)
(* Keep real boolean conditions through frontend constant folding. *)
external opaque : 'a -> 'a = "%opaque"
let condition = print_endline "condition"; opaque true
let other = print_endline "other"; opaque false
let () =
  print_endline (if condition then "pure yes" else "pure no");
  let value =
    if other then (print_endline "WRONG"; "wrong")
    else (print_endline "else effect"; "else value")
  in
  print_endline value;
  if (if condition then other else condition) then print_endline "WRONG"
  else print_endline "nested condition";
  print_endline "before argument";
  print_endline
    (if condition then
       (print_endline "outer effect";
        if other then (print_endline "WRONG"; "wrong")
        else (print_endline "inner effect"; "argument value"))
     else "wrong");
  print_endline "after argument"
