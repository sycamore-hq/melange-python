(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> print_endline "older"); at_exit (fun () -> at_exit (fun () -> print_endline "new"); print_endline "middle")
