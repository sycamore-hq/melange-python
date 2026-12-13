(* SPDX-License-Identifier: MIT *)
let n : int = [%py.raw "1 + 2"]
let () = print_endline (string_of_int n)
let () = assert (n * 3 = 9)
let () = assert (([%py.raw "1 + 2"] : int) * 3 = 9)
