(* SPDX-License-Identifier: MIT *)
let () = print_endline "B initialized"
let x = Sys.opaque_identity 40
let f n = x + n
let add a b = a + b
let class_ = 11
let class__ = 12
let class' = 13
let x' = 14
let x_prime = 15
let len = 16
let len_ = 17
exception E of int
let raise_e n = raise (E n)
