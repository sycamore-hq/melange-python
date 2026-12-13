(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type shape = Zero | Power of int | Mixed of int * int
let rec popcount n total =
  if n = 0 then total else popcount (n land (n - 1)) (total + 1)
let classify n =
  if n = 0 then Zero
  else if n land (n - 1) = 0 then Power n
  else Mixed (popcount n 0, n lxor (n land (n - 1)))
let reverse16 n =
  let source = ref n and result = ref 0 in
  for _i = 1 to 16 do
    result := (!result lsl 1) lor (!source land 1);
    source := !source lsr 1
  done; !result
let report n =
  let kind = match classify n with
    | Zero -> "zero" | Power p -> "power=" ^ string_of_int p
    | Mixed (count, low) -> "bits=" ^ string_of_int count ^ ", low=" ^ string_of_int low in
  print_endline (string_of_int n ^ ": " ^ kind ^
    ", parity=" ^ string_of_int (popcount n 0 land 1) ^
    ", reverse16=" ^ string_of_int (reverse16 n) ^
    ", gray=" ^ string_of_int (n lxor (n lsr 1)) ^
    ", half=" ^ string_of_int (n asr 1))
let () =
  let rec each = function [] -> () | n :: rest -> report n; each rest in
  each (opaque [0; 1; 2; 7; 42; 255; 32768; 65535]);
  let a = ref (opaque 123) and b = ref (opaque 456) in
  a := !a lxor !b; b := !a lxor !b; a := !a lxor !b;
  print_endline ("xor swap: " ^ string_of_int !a ^ "," ^ string_of_int !b)
