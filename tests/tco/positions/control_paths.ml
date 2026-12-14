(* SPDX-License-Identifier: MIT *)
(* Guarded overlapping or-patterns force static catches and static raises. *)
let rec guarded n pair =
  if n = 0 then 17 else
  match pair with
  | (0, x) | (x, 0) when x > 0 -> guarded (n-1) (x, 0)
  | (x, y) -> match x + y with
    | 0 -> guarded (n-1) (0, 1)
    | _ -> guarded (n-1) (0, x+y)

let rec mutual_match n pair =
  if n = 0 then 23 else
  match pair with
  | (0, x) | (x, 0) when x > 0 -> mutual_next (n-1) (x, 0)
  | (x, y) -> match x+y with
    | 0 -> mutual_next (n-1) (0, 1)
    | _ -> mutual_next (n-1) (0, x+y)
and mutual_next n pair =
  if n = 0 then 23 else
  match pair with
  | (0, x) | (x, 0) when x > 0 -> mutual_match (n-1) (x, 0)
  | _ -> mutual_match (n-1) (0, 1)

(* Failure is caught by its immediate caller, whose n must still be 1.
   Eliminating protected calls would either leak Failure or change this n. *)
let rec protected_call n =
  if n = 0 then failwith "bottom" else
  try protected_call (n-1)
  with Failure _ -> n
let rec protected_deep n =
  try if n = 0 then 0 else protected_deep (n-1)
  with Stack_overflow -> n
let rec protected_mutual n =
  if n = 0 then failwith "bottom" else
  try protected_other (n-1)
  with Failure _ -> n
and protected_other n =
  if n = 0 then failwith "bottom" else
  try protected_mutual (n-1)
  with Failure _ -> n

(* These recursive calls execute in the handler, after its protected body
   raises. Every transition must leave the handler without retaining a frame. *)
let rec handler_self n =
  if n = 0 then 17 else
  try failwith "next" with Failure _ -> handler_self (n - 1)

let rec handler_even n =
  if n = 0 then true else
  try failwith "even" with Failure _ -> handler_odd (n - 1)
and handler_odd n =
  if n = 0 then false else
  try failwith "odd" with Failure _ -> handler_even (n - 1)

let () = Mt.from_pair_suites __MODULE__ Mt.[
  "guarded_self", (fun _ -> Eq(17, guarded 100001 (0,1)));
  "nested_self", (fun _ -> Eq(17, guarded 100001 (0,0)));
  "guarded_mutual", (fun _ -> Eq(23, mutual_match 100001 (0,1)));
  "nested_mutual", (fun _ -> Eq(23, mutual_match 100001 (0,0)));
  "try_failure", (fun _ -> Eq(1, protected_call 100));
  "try_mutual_failure", (fun _ -> Eq(1, protected_mutual 100));
  "handler_self_deep", (fun _ -> Eq(17, handler_self 100000));
  "handler_mutual_deep", (fun _ -> Eq((true, false),
    (handler_even 100000, handler_odd 100000)));
  "try_stack_frames", (fun _ -> Ok(protected_deep 100000 > 0));
]
