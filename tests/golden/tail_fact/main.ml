(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let rec fact n acc =
  if n = 0 then acc else fact (n - 1) ((acc * (n mod 97)) mod 10007)
let rec fib n a b =
  if n = 0 then a else fib (n - 1) b ((a + b) mod 10007)
type choice = A | B | C
let rec switches n v s =
  if n = 0 then 42 else
  match v with
  | A -> switches (n - 1) (opaque B) s
  | B -> (match s with
      | "a" -> switches (n - 1) (opaque C) (opaque "b")
      | "b" -> switches (n - 1) (opaque C) (opaque "c")
      | _ -> switches (n - 1) (opaque C) (opaque "a"))
  | C -> let next = n - 1 in ignore (opaque next); switches next (opaque A) s
type pair = X of int | Y of int
let rec guarded n value =
  if n = 0 then 42 else
  match value with
  | (X x | Y x) when opaque false -> x
  | X _ | Y _ -> guarded (n - 1) (opaque (X 1))
let rec caught n =
  if n = 0 then raise Not_found
  else try caught (n - 1) with Not_found -> 42
let report (n : int) (expected : int) text = print_endline (if n = expected then text else "FAIL")
let () =
  report (fact 10000 1) 0 "fact 0";
  report (fib 10000 0 1) 21 "fib 21";
  report (switches 10000 (opaque A) (opaque "a")) 42 "switches 42";
  report (guarded 10000 (opaque (Y 1))) 42 "guarded 42";
  report (caught 5) 42 "caught 42"
