(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let rec f n =
  if n = 0 then 42
  else f (if opaque (n mod 2 = 0) then opaque (n - 1) else n - 1)
let rec multi n a b =
  if n = 0 then if a = 1 && b = 2 then 42 else 0
  else multi
    (if opaque (n mod 2 = 0) then opaque (n - 1) else n - 1)
    (let y = if opaque (a = 1) then opaque b else b in y)
    (let z = if opaque (b = 2) then opaque a else a in z)
let () =
  print_endline (if f 10000 = 42 then "42" else "FAIL");
  print_endline (if multi 10000 1 2 = 42 then "multi 42" else "FAIL")
