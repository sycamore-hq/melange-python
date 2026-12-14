(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> print_endline "older"); at_exit (fun () -> failwith "boom"); at_exit (fun () -> exit 7)
