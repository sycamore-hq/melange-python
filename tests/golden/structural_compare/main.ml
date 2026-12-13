(* SPDX-License-Identifier: MIT *)
type record = { z : float; a : int }
type variant = A | B of record | C of float list
let show a b =
  print_int (compare a b); print_newline ();
  print_endline (string_of_bool (a = b));
  print_endline (string_of_bool (a <> b));
  print_endline (string_of_bool (a < b));
  print_endline (string_of_bool (a <= b));
  print_endline (string_of_bool (a > b));
  print_endline (string_of_bool (a >= b))
let n = Sys.opaque_identity nan
let () =
  show n n; show n 1.; show 1. n;
  show (n, 1) (n, 1);
  show {z=n; a=1} {z=n; a=1};
  show (B {z=n; a=1}) (B {z=n; a=1});
  show (C [n]) (C [n]);
  show (Some n) (Some n);
  show [n] [n];
  show {z=1.; a=9} {z=2.; a=0};
  show (`Foo 1) (`Bar 2);
  show (Some None) None;
  show (ref [1;2]) (ref [1;3]);
  show "\255" "é";
  print_float (min n 1.); print_newline ();
  print_float (max n 1.); print_newline ();
  print_float (min 1. n); print_newline ();
  print_float (max 1. n); print_newline ();
  let f = Sys.opaque_identity (fun x -> x) in
  print_int (compare f f); print_newline ();
  let attempt op = try ignore (op f f); print_endline "unexpected" with
    Invalid_argument s -> print_endline s in
  attempt (=); attempt (<>); attempt (<); attempt (<=); attempt (>); attempt (>=);
  let g = Sys.opaque_identity (fun x -> x + 1) in
  (try ignore (compare f g); print_endline "unexpected" with
   Invalid_argument s -> print_endline s)

external hash : int -> int -> int -> 'a -> int = "caml_hash"
external string_hash : int -> string -> int = "caml_string_hash"
let () =
  print_int (hash 10 100 42 (1, "abc", -0.)); print_newline ();
  print_int (hash 10 100 42 [1;2;3]); print_newline ();
  print_int (hash 10 100 42 {z=1.;a=2}); print_newline ();
  print_int (hash 10 100 42 n); print_newline ();
  print_int (string_hash 42 "é"); print_newline ()

exception Z_first
exception A_second
exception Payload of int
let () =
  show Z_first A_second;
  show (Payload 1) (Payload 2);
  show Not_found (Failure "x");
  show (Failure "x") (Invalid_argument "x");
  show Not_found Not_found;
  print_endline (string_of_bool (hash 10 100 42 (Payload 1) = hash 10 100 42 (Payload 1)));
  print_int (hash 10 100 42 Not_found); print_newline ();
  print_int (hash 10 100 42 (Failure "x")); print_newline ()
