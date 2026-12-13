(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type state = { mutable value : int; calls : int ref }
let factory start =
  let shared = { value = start; calls = ref 0 } in
  let change delta =
    shared.value <- shared.value + delta; incr shared.calls; shared.value in
  let snapshot () = shared.value, !(shared.calls) in
  change, snapshot
let compose f g x = f (g x)
let apply f x = f x
let add a b c = a + b + c
let rec generate n acc =
  if n < 0 then acc else
    let captured = n in generate (n - 1) ((fun x -> captured + x) :: acc)
let rec each f = function [] -> () | x :: xs -> f x; each f xs
let emit label n = print_endline (label ^ "=" ^ string_of_int n)
let () =
  let change, snapshot = factory (opaque 10) in
  let inc = change 1 in emit "first" inc;
  let increment () = change 1 and decrement () = change (-1) in
  emit "shared increment" (increment ()); emit "shared decrement" (decrement ());
  let other, _ = factory 100 in emit "independent" (other 5);
  let value, calls = snapshot () in emit "value" value; emit "calls" calls;
  let closures = ref [] in
  for i = 0 to opaque 4 do closures := (fun () -> i) :: !closures done;
  each (fun f -> emit "loop capture" (f ())) !closures;
  let partial = (opaque add) 10 in
  emit "partial" (apply (partial 20) 3);
  emit "composed" (compose (partial 2) (fun n -> n * 3) 4);
  each (fun f -> emit "generated" (f 10)) (generate (opaque 4) []);
  let count, inspect = factory 0 in
  each (fun f -> emit "shared generated" (count (f 1))) (generate 3 []);
  let value, calls = inspect () in emit "final value" value; emit "final calls" calls
