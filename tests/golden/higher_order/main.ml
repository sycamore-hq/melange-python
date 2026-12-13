(* SPDX-License-Identifier: MIT *)
let f x y = x + y
let pass f = print_endline "pass"; f
let make x = fun y -> x + y
let rec fact n = if n <= 1 then 1 else n * fact (n - 1)
let rec even n = if n = 0 then true else odd (n - 1)
and odd n = if n = 0 then false else even (n - 1)
let () =
  if f 1 2 = 3 then print_endline "direct";
  let _returned = pass make in
  if make 3 4 = 7 then print_endline "higher order";
  if fact 6 = 720 then print_endline "factorial 720";
  if even 6 then if odd 5 then print_endline "mutual"
