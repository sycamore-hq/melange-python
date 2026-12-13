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
