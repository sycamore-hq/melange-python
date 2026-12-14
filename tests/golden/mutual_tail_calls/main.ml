(* SPDX-License-Identifier: MIT *)
let rec even n = n = 0 || odd (n - 1)
and odd n = n <> 0 && even (n - 1)

(* Three arities, with a self edge in the same SCC. *)
let rec f n = if n = 0 then 7 else g (n - 1) 11
and g n x = if n = 0 then x else if n mod 5 = 0 then g (n - 1) x else h (n - 1) x 13
and h n x y = if n = 0 then x + y else f (n - 1)

let rec collect n acc =
  if n = 0 then acc else
  let local = n + 10 in
  let cell = ref n in
  let capture () = cell := !cell + 1; n + local + !cell in
  gather (n - 1) (capture :: acc)
and gather n acc =
  if n = 0 then acc else
  let local = n + 20 in
  let cell = ref n in
  let capture () = cell := !cell + 1; n + local + !cell in
  collect (n - 1) (capture :: acc)

let local outer count =
  let rec a n = if n = 0 then outer else b (n - 1)
  and b n = if n = 0 then outer + 1 else a (n - 1)
  and bad n = if n = 0 then outer else 1 + worse (n - 1)
  and worse n = if n = 0 then outer + 1 else bad (n - 1)
  and helper n = n + outer in
  let shadow n =
    let rec a n = if n = 0 then outer + 2 else b (n - 1)
    and b n = if n = 0 then outer + 3 else a (n - 1) in
    a n in
  (a count, bad 8, helper 2, shadow count)

let counter = ref 0
let rec unit_a () =
  if !counter = 0 then 31 else (decr counter; unit_b ())
and unit_b () =
  if !counter = 0 then 32 else (decr counter; unit_a ())

let rec switch_a n x y =
  if n = 0 then x * 100 + y else
  match n mod 3 with
  | 0 -> switch_b (n - 1) y x
  | 1 -> let next = n - 1 in switch_a next y x
  | _ -> ignore n; switch_b (n - 1) y x
and switch_b n x y =
  if n = 0 then x * 100 + y else switch_a (n - 1) y x

let rec bad n = if n = 0 then 0 else 1 + worse (n - 1)
and worse n = if n = 0 then 1 else bad (n - 1)

let () =
  assert (even 100000 && not (odd 100000));
  assert (List.map even [100000; 100001] = [true; false]);
  assert (f 100000 = 11);
  assert (local 40 100000 = (40, 44, 42, 42));
  counter := 100000; assert (unit_a () = 31);
  assert (switch_a 100000 2 3 = 203);
  assert (bad 8 = 4);
  let captures = collect 5 [] in
  assert (List.map (fun fn -> fn ()) captures = [14; 27; 20; 33; 26]);
  assert (List.map (fun fn -> fn ()) captures = [15; 28; 21; 34; 27]);
  let captures = collect 100000 [] in
  assert (List.length captures = 100000);
  print_endline "mutual tail calls: OK"
