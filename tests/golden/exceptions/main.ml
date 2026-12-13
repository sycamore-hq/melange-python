(* SPDX-License-Identifier: MIT *)
exception Empty
exception Pair of int * string
exception Detail of { reason : string; mutable code : int }
exception Alias = Empty
let[@inline never] leaf () = raise (Pair (7, "payload"))
let[@inline never] middle () = leaf ()
let[@inline never] top () = middle ()
let[@warning "-8"] missing = function 0 -> ()
let () =
  (try raise Empty with Alias -> print_endline "empty alias");
  (try top () with Pair (7, s) -> print_endline s | _ -> print_endline "bad");
  (try raise (Detail {reason="record"; code=1}) with
    Detail r -> r.code <- 2; print_endline r.reason | _ -> ());
  (try raise Not_found with Not_found -> print_endline "not found");
  (try raise (Failure "failure") with Failure s -> print_endline s);
  (try raise (Invalid_argument "invalid") with Invalid_argument s -> print_endline s);
  (try let _ = 1 / 0 in () with Division_by_zero -> print_endline "division");
  (try raise End_of_file with End_of_file -> print_endline "end");
  (try assert false with Assert_failure _ -> print_endline "assert");
  (try raise (Match_failure ("file", 1, 2)) with Match_failure _ -> print_endline "match");
  (try missing 1 with Match_failure _ -> print_endline "missing arm");
  (try raise Stack_overflow with Stack_overflow -> print_endline "stack");
  (try raise (Sys_error "system") with Sys_error s -> print_endline s);
  let e = Pair (9, "identity") in
  (try (try raise e with caught -> raise caught) with
   caught -> if caught == e then print_endline "same" else print_endline "copied")

let[@inline never] check_identity x =
  try ignore (42 / x) with e ->
    if e == Division_by_zero then print_endline "division same";
    if e != Division_by_zero then print_endline "division different"
let[@inline never] mk () = let exception E in E
let rec exhaust n = 1 + exhaust (n + 1)
let () =
  check_identity 0;
  if Not_found == Not_found then print_endline "not found same";
  if End_of_file == End_of_file then print_endline "end same";
  if Stack_overflow == Stack_overflow then print_endline "stack same";
  (try ignore (exhaust 0) with e ->
    if e == Stack_overflow then print_endline "caught stack same"
    else print_endline "caught stack different");
  if Empty == Empty then print_endline "user same";
  let e = mk () in
  if e == e then print_endline "local same";
  if e != mk () then print_endline "local fresh";
  if mk () == mk () then print_endline "local incorrectly shared"
