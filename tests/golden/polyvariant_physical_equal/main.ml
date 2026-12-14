(* SPDX-License-Identifier: MIT *)
external repr : 'a -> 'b = "%identity"
let a = Sys.opaque_identity (repr `TagaByhPYOm)
let b = Sys.opaque_identity (repr `TageaMIUBgY)
let same_a = Sys.opaque_identity (repr `TagaByhPYOm)
let other = Sys.opaque_identity (repr `Other)
let text = Sys.opaque_identity (repr "TagaByhPYOm")
let () =
  if a == b then print_endline "equal";
  if a != b then print_endline "unequal";
  if a == same_a then print_endline "same name" else print_endline "wrong";
  if a != same_a then print_endline "wrong" else print_endline "same name equal";
  if a == other then print_endline "wrong" else print_endline "distinct tags";
  if a != other then print_endline "unequal tags" else print_endline "wrong";
  if a == text then print_endline "wrong" else print_endline "tag is not string";
  if a != text then print_endline "tag differs from string" else print_endline "wrong"
