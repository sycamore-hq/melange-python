(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let classify s = match s with
 | "" -> "empty" | "a" -> "a" | "ab" -> "ab" | "abc" -> "abc"
 | "é" -> "unicode" | "\"\n\\" -> "escaped"
 | "false" when opaque false -> "FAIL"
 | "guard" when opaque true -> "guard" | _ -> "fallback"
let () =
 print_endline (classify (opaque ""));
 print_endline (classify (opaque "a"));
 print_endline (classify (opaque "ab"));
 print_endline (classify (opaque "abc"));
 print_endline (classify (opaque "abcd"));
 print_endline (classify (opaque "é"));
 print_endline (classify (opaque "\"\n\\"));
 print_endline (classify (opaque "guard"));
 print_endline (classify (opaque "false"));
 print_endline (classify (opaque "other"))
