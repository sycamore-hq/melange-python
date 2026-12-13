(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
external format : string -> float -> string = "caml_format_float"
external format_int : string -> int -> string = "caml_format_int"
external compare_float : float -> float -> int = "caml_float_compare"
external parse : string -> float = "caml_float_of_string"
external abs_float : float -> float = "caml_abs_float"
external copysign : float -> float -> float = "caml_copysign_float"
external classify_float : float -> fpclass = "caml_classify_float"
external sqrt : float -> float = "caml_sqrt_float"
let infinity = 1. /. 0.
let neg_infinity = -1. /. 0.
let f x = print_endline (format "%.12g" x)
let i x = print_endline (format_int "%d" x)
let b x = print_endline (if x then "true" else "false")
let () =
 let a = opaque 7.5 and c = opaque 2. in
 f (a +. c); f (a -. c); f (a *. c); f (a /. c);
 f (-. (opaque 0.)); f (opaque (-0.)); f (abs_float (-0.));
 f (1. /. opaque (-0.)); f ((-1.) /. opaque (-0.));
 f (1. /. opaque 0.); b (classify_float (0. /. opaque 0.) = FP_nan);
 b (classify_float ((-0.) /. opaque 0.) = FP_nan);
 b (classify_float (nan /. opaque 0.) = FP_nan);
 let n = opaque nan in
 b (n = n); b (n <> n); b (n < a); b (n <= a); b (n > a); b (n >= a);
 b (not (n < a)); b (opaque (-0.) = opaque 0.);
 i (compare_float n n); i (compare_float n neg_infinity);
 i (int_of_float (opaque (-3.9))); f (float_of_int (opaque (-42)));
 f (parse "-0.0"); f (parse "0x1.8p+2");
 f (copysign 1. (-0.)); f (sqrt 9.); f infinity; f neg_infinity
