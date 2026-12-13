(* SPDX-License-Identifier: MIT *)
module R = F.F
    (struct let x = print_int 1; 1 end)
    (struct let x = print_int 2; 2 end)
let () = print_int R.x
