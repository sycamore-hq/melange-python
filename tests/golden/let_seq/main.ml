(* SPDX-License-Identifier: MIT *)
let () =
  print_endline "start";
  let _unused = print_endline "unused" in
  let outer = (print_endline "outer rhs"; "outer") in
  let alias = outer in
  let outer = (print_endline "shadow rhs"; "shadow") in
  let nested =
    let _ = print_endline "nested rhs" in
    print_endline alias;
    outer
  in
  print_endline nested;
  (print_endline "seq 1"; print_endline "seq 2");
  print_endline "end"
