(* SPDX-License-Identifier: MIT *)
module Alias = B
let () =
  print_int B.x; print_newline ();
  print_int (B.f 2); print_newline ();
  print_int (B.add 20 22); print_newline ();
  let partial = B.add 19 in
  print_int (partial 23); print_newline ();
  let higher f = f 2 in
  print_int (higher B.f); print_newline ();
  print_int Alias.x; print_newline ();
  print_int B.class_; print_newline ();
  print_int B.class__; print_newline ();
  print_int B.class'; print_newline ();
  print_int B.x'; print_newline ();
  print_int B.x_prime; print_newline ();
  print_int B.len; print_newline ();
  print_int B.len_; print_newline ();
  (try B.raise_e 42 with B.E n -> print_int n; print_newline ())
