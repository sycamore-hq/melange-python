(* SPDX-License-Identifier: MIT *)
let rec build n acc = if n = 0 then acc else build (n - 1) (n :: acc)
let rec length acc = function [] -> acc | _ :: tl -> length (acc + 1) tl
let () = print_endline (if length 0 (build 1000000 []) = 1000000 then "1000000" else "FAIL")
