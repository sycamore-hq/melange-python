(* SPDX-License-Identifier: MIT *)
let () = at_exit (fun () -> failwith "boom"); for _i = 1 to 2500 do at_exit (fun () -> exit 7) done; at_exit (fun () -> try exit 7 with Failure s -> print_endline s)
