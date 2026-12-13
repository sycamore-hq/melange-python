(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type summary = { start : int; steps : int; peak : int }
let explore start =
  let rec loop n steps peak =
    if n = 1 then { start; steps; peak }
    else let next = if n mod 2 = 0 then n / 2 else 3 * n + 1 in
      loop next (steps + 1) (max peak next)
  in loop start 0 start
let report s =
  print_endline ("start=" ^ string_of_int s.start ^ ", steps=" ^ string_of_int s.steps ^
    ", peak=" ^ string_of_int s.peak)
let () =
  let rec each = function [] -> () | n :: rest -> report (explore n); each rest in
  each (opaque [1; 2; 3; 7; 27; 97]);
  let longest = ref (explore 1) and highest = ref (explore 1) and total = ref 0 in
  for n = 1 to opaque 100 do
    let s = explore n in
    total := !total + s.steps;
    if s.steps > (!longest).steps then longest := s;
    if s.peak > (!highest).peak then highest := s
  done;
  print_endline "longest in 1..100:"; report !longest;
  print_endline "highest in 1..100:"; report !highest;
  print_endline ("total steps=" ^ string_of_int !total)
