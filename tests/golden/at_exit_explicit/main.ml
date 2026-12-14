(* SPDX-License-Identifier: MIT *)
let () =
  let count = ref 0 in
  at_exit (fun () -> incr count; assert (!count = 2); print_endline "first");
  at_exit (fun () -> incr count; assert (!count = 1); print_endline "second");
  print_endline "work"; exit 0
