(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> print_endline "older"); for _i = 1 to 2500 do at_exit (fun () -> exit 7) done; exit 0
