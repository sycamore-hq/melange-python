(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> print_endline "older"); at_exit (fun () -> failwith "old"); at_exit (fun () -> failwith "new")
