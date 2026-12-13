(* SPDX-License-Identifier: MIT *)
external fi32 : string -> int32 -> string = "caml_int32_format"
external fi64 : string -> int64 -> string = "caml_int64_format"
external fni : string -> nativeint -> string = "caml_nativeint_format"
external i32 : string -> int32 = "caml_int32_of_string"
external i64 : string -> int64 = "caml_int64_of_string"
let si = string_of_int
external hx : float -> int -> char -> string = "caml_hexstring_of_float"
external ff : string -> float -> string = "caml_format_float"
external sign : float -> bool = "caml_signbit_float"
external next : float -> float -> float = "caml_nextafter_float"
external fma : float -> float -> float -> float = "caml_fma_float"
external ldexp : float -> int -> float = "caml_ldexp_float"
external frexp : float -> float * int = "caml_frexp_float"
external modf : float -> float * float = "caml_modf_float"
external acosh : float -> float = "caml_acosh_float"
external asinh : float -> float = "caml_asinh_float"
external atanh : float -> float = "caml_atanh_float"
external cbrt : float -> float = "caml_cbrt_float"
external cosh : float -> float = "caml_cosh_float"
external sinh : float -> float = "caml_sinh_float"
external tanh : float -> float = "caml_tanh_float"
external erf : float -> float = "caml_erf_float"
external erfc : float -> float = "caml_erfc_float"
external exp2 : float -> float = "caml_exp2_float"
external log2 : float -> float = "caml_log2_float"
external trunc : float -> float = "caml_trunc_float"
external round : float -> float = "caml_round_float"
let infinity = 1. /. 0.
let () =
  print_endline (fi32 "%ld" (i32 "-2147483648"));
  print_endline (fi64 "%Lx" (i64 "0xffffffffffffffff"));
  print_endline (si (-42));
  print_endline (string_of_float 1.);
  print_endline (string_of_float (-0.));
  print_endline (string_of_float infinity);
  print_endline (hx (-0.) (-1) '-');
  print_endline (hx 1.5 3 '+');
  print_endline (hx infinity (-1) '-');
  print_endline (ff "%.3e" (float_of_string "0x1.8p1"));
  print_endline (string_of_bool (sign (-0.)));
  print_endline (hx (next 0. 1.) (-1) '-');
  print_endline (hx (fma 0x1.0000000000001p0 0x1.fffffffffffffp-1 (-1.)) (-1) '-');
  print_endline (hx (ldexp 1. (-1022)) (-1) '-');
  let a, b = frexp 12. in print_float a; print_newline (); print_int b; print_newline ();
  let a, b = modf (-1.25) in print_float a; print_newline (); print_float b; print_newline ();
  print_endline (ff "%.6g" (acosh 0.5));
  print_endline (ff "%.6g" (asinh 0.5));
  print_endline (ff "%.6g" (atanh 0.5));
  print_endline (ff "%.6g" (cbrt 0.5));
  print_endline (ff "%.6g" (cosh 0.5));
  print_endline (ff "%.6g" (sinh 0.5));
  print_endline (ff "%.6g" (tanh 0.5));
  print_endline (ff "%.6g" (erf 0.5));
  print_endline (ff "%.6g" (erfc 0.5));
  print_endline (ff "%.6g" (exp2 0.5));
  print_endline (ff "%.6g" (log2 0.5));
  print_endline (ff "%.6g" (trunc 0.5));
  print_endline (ff "%.6g" (round 0.5))

external acos : float -> float = "caml_acos_float"
external asin : float -> float = "caml_asin_float"
external log10 : float -> float = "caml_log10_float"
let () =
  print_endline (string_of_bool (sign (acos 2.)));
  print_endline (string_of_bool (sign (asin 2.)));
  print_endline (string_of_bool (sign (log10 (-1.))));
  print_endline (hx (float_of_string "0x1.00000000000011p-1023") (-1) '-');
  print_endline (hx (float_of_string "0x1p 3") (-1) '-');
  print_endline (hx (float_of_string "0x1p\t-3") (-1) '-');
  (try ignore (float_of_string " 0x1p 3") with Failure s -> print_endline s);
  print_endline (string_of_bool (sign (fma 0. infinity (float_of_string "nan"))))

let () =
  print_endline (ff "%lf" 1.);
  print_endline (ff "%+.2le" 1.5);
  print_endline (ff "%lg" 1.5);
  print_endline (ff "%lE" 1.5);
  print_endline (ff "%lG" 1.5);
  print_endline (ff "%lF" 1.5)
