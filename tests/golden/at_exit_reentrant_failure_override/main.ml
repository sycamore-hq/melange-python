(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> exit 8); at_exit (fun () -> failwith "boom"); at_exit (fun () -> exit 7)
