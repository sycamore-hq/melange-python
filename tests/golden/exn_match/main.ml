(* SPDX-License-Identifier: MIT *)
exception A of int
exception B of string
exception C
exception Exception
let caml_exceptions = 17
let classify f = try f () with
  | A 1 -> "one"
  | A _ -> "other"
  | B s -> s
  | _ -> "wildcard"
let () =
  print_endline (classify (fun () -> raise (A 1)));
  print_endline (classify (fun () -> raise (A 2)));
  print_endline (classify (fun () -> raise (B "bee")));
  print_endline (classify (fun () -> raise C));
  (try (try raise (B "outer") with A _ -> ()) with B s -> print_endline s);
  let x = try raise (A 3) with A n -> n in
  if x = 3 then print_endline "expression";
  (try raise Exception with Exception -> if caml_exceptions = 17 then print_endline "shadow safe")
type t = ..
type t += V of int | R of { value : string }
let () =
  let x = V 4 in
  (match x with V 4 -> print_endline "open positional" | _ -> ());
  (match R {value="open record"} with R r -> print_endline r.value | _ -> ())
