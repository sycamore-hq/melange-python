(* SPDX-License-Identifier: MIT *)
let () = for i = 1 to 2500 do at_exit (fun () -> if i = 1 then print_endline "first") done
