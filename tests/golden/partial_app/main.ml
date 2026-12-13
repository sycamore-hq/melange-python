(* SPDX-License-Identifier: MIT *)
let curry a b c = a + b + c
let one f x = (Sys.opaque_identity f) x
let two f x y = (Sys.opaque_identity f) x y
let over f a b c = (Sys.opaque_identity f) a b c
let returning a = print_endline "returning"; fun b c -> a + b + c
let report n = if n = 6 then print_endline "6" else print_endline "wrong"
let apply4 f x0 x1 x2 x3 = (Sys.opaque_identity f) x0 x1 x2 x3
let first4 x0 x1 x2 x3 = x0 + x1 + x2 + x3
let apply5 f x0 x1 x2 x3 x4 = (Sys.opaque_identity f) x0 x1 x2 x3 x4
let first5 x0 x1 x2 x3 x4 = x0 + x1 + x2 + x3 + x4
let apply6 f x0 x1 x2 x3 x4 x5 = (Sys.opaque_identity f) x0 x1 x2 x3 x4 x5
let first6 x0 x1 x2 x3 x4 x5 = x0 + x1 + x2 + x3 + x4 + x5
let apply7 f x0 x1 x2 x3 x4 x5 x6 = (Sys.opaque_identity f) x0 x1 x2 x3 x4 x5 x6
let first7 x0 x1 x2 x3 x4 x5 x6 = x0 + x1 + x2 + x3 + x4 + x5 + x6
let apply8 f x0 x1 x2 x3 x4 x5 x6 x7 = (Sys.opaque_identity f) x0 x1 x2 x3 x4 x5 x6 x7
let first8 x0 x1 x2 x3 x4 x5 x6 x7 = x0 + x1 + x2 + x3 + x4 + x5 + x6 + x7
let apply9 f x0 x1 x2 x3 x4 x5 x6 x7 x8 = (Sys.opaque_identity f) x0 x1 x2 x3 x4 x5 x6 x7 x8
let first9 x0 x1 x2 x3 x4 x5 x6 x7 x8 = x0 + x1 + x2 + x3 + x4 + x5 + x6 + x7 + x8
let () =
  report (one (one (one curry 1) 2) 3);
  report (one (two curry 1 2) 3);
  report (over returning 1 2 3);
  report (one (two returning 1 2) 3);
  report (apply4 first4 6 0 0 0);
  report (apply5 first5 6 0 0 0 0);
  report (apply6 first6 6 0 0 0 0 0);
  report (apply7 first7 6 0 0 0 0 0 0);
  report (apply8 first8 6 0 0 0 0 0 0 0);
  report (apply9 first9 6 0 0 0 0 0 0 0 0)
