(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> print_endline "older"); at_exit (fun () -> failwith "boom"); (try exit 0 with Failure _ -> print_endline "caught")
