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

external parse_int : string -> int = "caml_int_of_string"
let show text = print_endline ("[" ^ text ^ "]")
let parse_i text =
 try i (parse_int (opaque text)) with Failure msg -> print_endline msg
let parse_f text =
 try f (parse (opaque text)) with Failure msg -> print_endline msg
let () =
 f (opaque 0x1_0p1024); f (opaque (-0x1_0p1024)); f (opaque 1e309);
 f (opaque (-0.0)); f (opaque 0x1p-1074);
 parse_i "_1"; parse_i "+_1"; parse_i "-_1"; parse_i "_";
 parse_i "0x_1"; parse_i "0x"; parse_i "1_000";
 parse_i "0u1"; parse_i "0u_1"; parse_i "1__0"; parse_i "1_";
 parse_f " 1"; parse_f "1 "; parse_f "\t1.5\n"; parse_f "\t1.5";
 parse_f "_1"; parse_f "_"; parse_f "0x1_0p1024";
 parse_f "-0x1_0p1024"; parse_f "inf"; parse_f "-inf"; parse_f "nan";
 show (format_int "%#o" (opaque 8));
 show (format_int "%#o" (opaque 0));
 show (format_int "%#08o" (opaque 8));
 show (format_int "%-#8.4o" (opaque 8));
 show (format "%8.2F" (parse "nan"));
 show (format "%+08E" (parse "nan"));
 show (format "%-+8g" (parse "inf"));
 show (format "% 8G" (parse "inf"));
 show (format "%08f" (parse "-inf"));
 show (format "%A" (parse "nan"));
 show (format "%+08F" (parse "-nan"))

let rec formats = function
 | [] -> ()
 | fmt :: rest ->
   show (format fmt (parse "nan"));
   show (format fmt (parse "-inf"));
   show (format fmt (parse "inf"));
   formats rest
let () = formats [
 "%8.2f";
 "%+8.2f";
 "% 8.2f";
 "%-8.2f";
 "%+08.2f";
 "%-+8.2f";
 "%8.2F";
 "%+8.2F";
 "% 8.2F";
 "%-8.2F";
 "%+08.2F";
 "%-+8.2F";
 "%8.2e";
 "%+8.2e";
 "% 8.2e";
 "%-8.2e";
 "%+08.2e";
 "%-+8.2e";
 "%8.2E";
 "%+8.2E";
 "% 8.2E";
 "%-8.2E";
 "%+08.2E";
 "%-+8.2E";
 "%8.2g";
 "%+8.2g";
 "% 8.2g";
 "%-8.2g";
 "%+08.2g";
 "%-+8.2g";
 "%8.2G";
 "%+8.2G";
 "% 8.2G";
 "%-8.2G";
 "%+08.2G";
 "%-+8.2G";
 "%8.2a";
 "%+8.2a";
 "% 8.2a";
 "%-8.2a";
 "%+08.2a";
 "%-+8.2a";
 "%8.2A";
 "%+8.2A";
 "% 8.2A";
 "%-8.2A";
 "%+08.2A";
 "%-+8.2A";
]
