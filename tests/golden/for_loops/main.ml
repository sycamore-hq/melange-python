(* SPDX-License-Identifier: MIT *)
let range = Sys.opaque_identity "source range"
let () =
  print_endline range;
  for i = 1 to 3 do
    if i = 1 then print_endline "up 1" else
    if i = 2 then print_endline "up 2" else print_endline "up 3"
  done;
  for i = 3 downto 1 do
    if i = 1 then print_endline "down 1" else
    if i = 2 then print_endline "down 2" else print_endline "down 3"
  done;
  for _i = 2 to 2 do print_endline "single up" done;
  for _i = 2 downto 2 do print_endline "single down" done;
  for _i = (print_endline "up start"; 1)
      to (print_endline "up stop"; 2) do print_endline "up body" done;
  for _i = (print_endline "down start"; 2)
      downto (print_endline "down stop"; 1) do print_endline "down body" done;
  for _i = (print_endline "empty up start"; 2)
      to (print_endline "empty up stop"; 1) do print_endline "wrong" done;
  for _i = (print_endline "empty down start"; 1)
      downto (print_endline "empty down stop"; 2) do print_endline "wrong" done;
  for _i = 1 to 2 do
    for _j = 2 downto 1 do print_endline "nested" done
  done;
  let () = for _i = 1 to 1 do print_endline "unit body" done in
  print_endline "unit result"
