(* SPDX-License-Identifier: LGPL-2.1-or-later AND MIT *)
(* Upstream Melange declarations: LGPL-2.1-or-later.
   Added Python Mt harness drivers and regressions: MIT. *)
(* Port of compiler/jscomp/test/test_order_tailcall.ml; provenance in README.md. *)


let rec f x y =
  f y  x

let rec f1 x y z =
  print_endline z;
  f1 y z x

let rec f2 x y =
  f2 x (y + 10)

let rec f3 x y =
  f3 y (x + 10)

let rec f4 x y =
  f4 (x + 10) (y + x)


let rec f5 x y z  =
  f5 (y + 10) (z + 20) z


(** tail call as well *)
let rec f6 b =
  b && f6 b

let rec f7 b =
  b || f7 b


let rec f8 x y =
  if x > 10  then
    f8 x (y+1)
  else if x < 5 then
    f8 (x - 1) y
  else if x > 6 then
    f8 (x - 2 ) y
  else
    f8 x (y+1) + f8 (x - 1) y

(* Added terminating versions of upstream's infinite patterns and Mt driver.
   Bounded x/y values avoid conflating argument order with int overflow. *)
let rec swap n x y = if n = 0 then (x,y) else swap (n-1) y x
let rec dependent n x y = if n = 0 then (x,y) else dependent (n-1) x (y+10)
let rec swap_add n x y = if n = 0 then (x,y) else swap_add (n-1) y (x+10)
let rec both n x y = if n = 0 then (x,y) else both (n-1) ((x+10) mod 97) ((y+x) mod 97)
let rec triple n x y z = if n = 0 then (x,y,z) else triple (n-1) (y+10) (z+20) z
let rec bounded_and n b = if n = 0 then true else b && bounded_and (n-1) b
let rec bounded_or n b = if n = 0 then false else b || bounded_or (n-1) b
let rec mixed n x =
  if n = 0 then x
  else if x > 10 then mixed (n-1) (x+1)
  else if x < 5 then mixed (n-1) (x-1)
  else if x > 6 then mixed (n-1) (x-2)
  else mixed (n-1) x + mixed (n-1) (x-1)
let () = Mt.from_pair_suites __MODULE__ Mt.[
  "swap", (fun _ -> Eq((2,1), swap 100001 1 2));
  "dependent", (fun _ -> Eq((1,1000012), dependent 100001 1 2));
  "swap_add", (fun _ -> Eq((500002,500011), swap_add 100001 1 2));
  "both", (fun _ -> Eq((38,12), both 100001 1 2));
  "triple", (fun _ -> Eq((33,23,3), triple 100001 1 2 3));
  "f6_f7", (fun _ -> Eq((false,true), (f6 false, f7 true)));
  "bounded_boolean", (fun _ -> Eq((true,false), (bounded_and 100001 true, bounded_or 100001 false)));
  "mixed_deep", (fun _ -> Eq((100012,-100000,-99997), (mixed 100001 11, mixed 100001 1, mixed 100001 4)));
  "mixed_non_tail", (fun _ -> Eq(11, mixed 1 6));
]
