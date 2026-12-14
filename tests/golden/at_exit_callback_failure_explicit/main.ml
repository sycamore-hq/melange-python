(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> print_endline "older"); at_exit (fun () -> failwith "boom"); exit 0
