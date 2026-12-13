(* SPDX-License-Identifier: MIT *)
type rule = Rule of (int -> bool) * string
let classic n = match (n mod 3 = 0, n mod 5 = 0) with
  | true, true -> "FizzBuzz" | true, false -> "Fizz"
  | false, true -> "Buzz" | false, false -> string_of_int n
let rec apply n = function
  | [] -> ""
  | Rule (predicate, label) :: rest ->
    (if predicate n then label else "") ^ apply n rest
let custom rules n = match apply n rules with "" -> string_of_int n | s -> s
let multiple d = fun n -> n mod d = 0
let () =
  print_endline "classic 1..30:";
  for n = 1 to 30 do print_endline (classic n) done;
  print_endline "custom 1..15:";
  let rules = [Rule (multiple 2, "Even"); Rule (multiple 3, "Tri"); Rule (multiple 7, "Sept")] in
  let n = ref 1 in
  while !n <= 15 do print_endline (custom rules !n); incr n done
