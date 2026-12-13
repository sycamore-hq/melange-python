(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type identity = { name : string; number : int }
type account = { owner : identity; mutable balance : int; entries : int ref }
type transaction = Deposit of int | Withdraw of int | Transfer of account * int
let statement a =
  print_endline (a.owner.name ^ " #" ^ string_of_int a.owner.number ^
    ": balance=" ^ string_of_int a.balance ^ ", entries=" ^ string_of_int !(a.entries))
let apply a = function
  | Deposit n when n > 0 ->
    a.balance <- a.balance + n; incr a.entries; "deposit " ^ string_of_int n
  | Withdraw n when n > 0 && n <= a.balance ->
    a.balance <- a.balance - n; incr a.entries; "withdraw " ^ string_of_int n
  | Transfer (b, n) when n > 0 && n <= a.balance && a != b ->
    a.balance <- a.balance - n; b.balance <- b.balance + n;
    incr a.entries; incr b.entries; "transfer " ^ string_of_int n ^ " to " ^ b.owner.name
  | _ -> "rejected"
let () =
  let owner = { name = "Ada"; number = 101 } in
  let ada = opaque { owner; balance = 100; entries = ref 0 } in
  let bob = { owner = { name = "Bob"; number = 202 }; balance = 30; entries = ref 0 } in
  let opening = { ada with entries = ref 0 } in
  let rec process = function [] -> () | tx :: rest ->
    print_endline (apply ada tx); statement ada; process rest in
  statement opening;
  process [Deposit 25; Withdraw 40; Transfer (bob, 50); Withdraw 100; Deposit (-1); Transfer (ada, 1)];
  statement bob;
  print_endline "opening snapshot:"; statement opening
