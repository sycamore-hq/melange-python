(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let rec sum n acc = if n = 0 then acc else sum (n - 1) (acc + n)
let rec alternate n acc =
  if n = 0 then acc
  else alternate (n - 1) (if n mod 2 = 0 then acc + n else acc - n)
let rec filtered n acc count =
  if n = 0 then acc, count
  else if n mod 3 = 0 then filtered (n - 1) (acc + n) (count + 1)
  else filtered (n - 1) acc count
let report label n = print_endline (label ^ "=" ^ string_of_int n)
let () =
  let n = opaque 10000 in
  report "sum 1..10000" (sum n 0);
  report "alternating 10000" (alternate n 0);
  let total, count = filtered n 0 0 in
  report "multiples of 3 sum" total; report "multiples of 3 count" count;
  report "sum empty" (sum 0 0);
  report "sum 1..12000" (sum (opaque 12000) 0)
