(* SPDX-License-Identifier: MIT *)
let () =
  let x = ref 0 in
  while !x < 3 do
    print_endline "simple body";
    x := !x + 1
  done;
  let () = x := 0 in
  let () = while (print_endline "condition"; x := !x + 1; !x < 3) do
    print_endline "effectful body"
  done in
  if !x = 3 then print_endline "unit result" else print_endline "wrong";
  let () = while false do print_endline "wrong" done in
  print_endline "empty while unit"
