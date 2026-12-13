(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let constant = function `A -> "A" | `B -> "B" | `C -> "C"
let payload = function `Left n -> n | `Right n -> n + 1
let mixed = function
 | `Empty -> "empty"
 | `Value n when n > 0 -> "positive"
 | `Value _ -> "value"
 | `Pair (`Inner n, _) -> if n = 3 then "nested" else "other"
let () =
 print_endline (constant (opaque `A));
 print_endline (constant (opaque `B));
 print_endline (constant (opaque `C));
 print_endline (if payload (opaque (`Left 4)) = 4 then "left" else "FAIL");
 print_endline (if payload (opaque (`Right 4)) = 5 then "right" else "FAIL");
 print_endline (mixed (opaque `Empty));
 print_endline (mixed (opaque (`Value 3)));
 print_endline (mixed (opaque (`Value 0)));
 print_endline (mixed (opaque (`Pair (`Inner 3, 4))));
 print_endline (if opaque `A == opaque `A then "immediate" else "FAIL");
 let x = opaque (`Value 4) in
 print_endline (if x == x then "self" else "FAIL");
 print_endline (if x != opaque (`Value 5) then "distinct" else "FAIL")
