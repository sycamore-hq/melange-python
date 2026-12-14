(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> failwith "boom"); at_exit (fun () -> try exit 7 with Failure s -> print_endline s); exit 0
