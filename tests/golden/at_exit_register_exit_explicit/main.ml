(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> print_endline "older"); at_exit (fun () -> at_exit (fun () -> print_endline "new"); exit 7); exit 0
