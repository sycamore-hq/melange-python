(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let make n = let r = ref n in (fun () -> incr r; !r), r
type holder = { cell : int ref }
let returned n = ref n
let () =
  let f,r = make 2 in
  print_endline (if f () = 3 then "closure" else "FAIL");
  print_endline (if !r = 3 then "closure" else "FAIL");
  let h = opaque { cell = returned 5 } in
  h.cell := 9; decr h.cell; incr h.cell;
  print_endline (if !(h.cell) = 9 then "escaped" else "FAIL");
  let alias = opaque r and other = opaque (ref 3) in
  print_endline (if alias == r then "identity" else "FAIL");
  print_endline (if alias != other then "identity" else "FAIL");
  decr r; decr r;
  print_endline (if !r = 1 then "negative offset" else "FAIL")
