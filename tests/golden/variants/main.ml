(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type t = A | B | C of int * string | D of { value : int; mutable count : int }
type single = Only of int
let classify = function
  | A -> "A" | B -> "B"
  | C (n, _) when n > 0 -> "positive"
  | C (_, "nested") -> "nested"
  | C _ -> "C"
  | D {value; count} -> if value = count then "same" else "different"
let single = function Only n -> n
let fresh () = D {value=4;count=4}
let () =
  print_endline (classify (opaque A));
  print_endline (classify (opaque B));
  print_endline (classify (opaque (C (2,"x"))));
  print_endline (classify (opaque (C (0,"nested"))));
  print_endline (classify (opaque (C (0,"x"))));
  let x = opaque (fresh ()) in
  print_endline (classify x);
  (match x with D r -> r.count <- 8 | _ -> ());
  print_endline (classify x);
  print_endline (classify (opaque (fresh ())));
  print_endline (if single (opaque (Only 7)) = 7 then "single" else "FAIL")
