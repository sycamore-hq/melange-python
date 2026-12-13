(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
external create : int -> bytes = "caml_create_bytes"
external unsafe_of_string : string -> bytes = "%bytes_of_string"
external to_string : bytes -> string = "%bytes_to_string"
external length : bytes -> int = "%bytes_length"
external get : bytes -> int -> char = "%bytes_safe_get"
external set : bytes -> int -> char -> unit = "%bytes_safe_set"
external unsafe_blit : bytes -> int -> bytes -> int -> int -> unit = "caml_blit_bytes"
external unsafe_blit_string : string -> int -> bytes -> int -> int -> unit = "caml_blit_string"
external unsafe_fill : bytes -> int -> int -> char -> unit = "caml_fill_bytes"
external compare : bytes -> bytes -> int = "caml_bytes_compare"
external equal : bytes -> bytes -> bool = "caml_bytes_equal"
let concat a b = a ^ b
external swap : int -> int = "%bswap16"
external format : string -> int -> string = "caml_format_int"
let i x = print_endline (format "%d" x)
let b x = print_endline (if x then "true" else "false")
let check f = try f (); print_endline "FAIL" with Invalid_argument msg -> print_endline msg
let of_string s =
 let src = unsafe_of_string s in let dst = create (length src) in
 unsafe_blit src 0 dst 0 (length src); dst
let range b pos n name =
 if pos < 0 || n < 0 || pos > length b - n then invalid_arg name
let blit src pos dst off n =
 range src pos n "Bytes.blit"; range dst off n "Bytes.blit";
 unsafe_blit src pos dst off n
let blit_string src pos dst off n =
 range (unsafe_of_string src) pos n "String.blit / Bytes.blit_string";
 range dst off n "String.blit / Bytes.blit_string"; unsafe_blit_string src pos dst off n
let fill dst pos n ch = range dst pos n "String.fill / Bytes.fill"; unsafe_fill dst pos n ch
let sub src pos len = let dst = create len in blit src pos dst 0 len; dst
external load16_safe : bytes -> int -> int = "%caml_bytes_get16"
external store16_safe : bytes -> int -> int -> unit = "%caml_bytes_set16"
external text16_safe : string -> int -> int = "%caml_string_get16"
external load16_unsafe : bytes -> int -> int = "%caml_bytes_get16u"
external store16_unsafe : bytes -> int -> int -> unit = "%caml_bytes_set16u"
external text16_unsafe : string -> int -> int = "%caml_string_get16u"
external load32_safe : bytes -> int -> int32 = "%caml_bytes_get32"
external store32_safe : bytes -> int -> int32 -> unit = "%caml_bytes_set32"
external text32_safe : string -> int -> int32 = "%caml_string_get32"
external load32_unsafe : bytes -> int -> int32 = "%caml_bytes_get32u"
external store32_unsafe : bytes -> int -> int32 -> unit = "%caml_bytes_set32u"
external text32_unsafe : string -> int -> int32 = "%caml_string_get32u"
external load64_safe : bytes -> int -> int64 = "%caml_bytes_get64"
external store64_safe : bytes -> int -> int64 -> unit = "%caml_bytes_set64"
external text64_safe : string -> int -> int64 = "%caml_string_get64"
external load64_unsafe : bytes -> int -> int64 = "%caml_bytes_get64u"
external store64_unsafe : bytes -> int -> int64 -> unit = "%caml_bytes_set64u"
external text64_unsafe : string -> int -> int64 = "%caml_string_get64u"
let () =
 let raw = opaque "\xff\xfe\x80\xc0\xed\xa0\x80" in
 let text = opaque "café 日本語 🦀" in
 let buf = of_string text in
 i (length buf); b (to_string buf = text);
 let bytes = of_string raw in
 b (to_string bytes = raw); i (Char.code (get bytes 0));
 set bytes 0 'A'; b (raw.[0] = '\xff');
 fill bytes 1 2 '!'; b (to_string (sub bytes 0 3) = "A!!");
 let overlap = of_string "abcdef" in
 blit overlap 0 overlap 1 5; print_endline (to_string overlap);
 blit overlap 1 overlap 0 5; print_endline (to_string overlap);
 blit_string text 3 overlap 0 2; b (to_string (sub overlap 0 2) = "é");
 i (compare (of_string raw) (of_string text)); b (equal (of_string raw) (of_string raw));
 b (concat (opaque "\xc3") (opaque "\xa9") = "é");
 b (concat (opaque "\xed") (opaque "\xa0\x80") = "\xed\xa0\x80");
 i (swap (opaque 0x1234));
 check (fun () -> ignore (create (-1)));
 check (fun () -> ignore (get bytes (-1)));
 check (fun () -> set bytes (length bytes) 'x');
 check (fun () -> blit bytes 0 bytes 1 (length bytes));
 check (fun () -> blit_string raw (-1) bytes 0 0);
 check (fun () -> fill bytes 0 (-1) 'x');
 let buf = create 10 in store16_safe buf 1 (opaque (65535));
 let dst = create 10 in store16_safe dst 1 (load16_safe buf 1); b (equal buf dst);
 store16_safe dst 1 (text16_safe (to_string buf) 1); b (equal buf dst);
 store16_safe dst 0 (text16_safe raw 0); b (equal (sub dst 0 2) (sub (of_string raw) 0 2));
 let buf = create 10 in store16_unsafe buf 1 (opaque (65535));
 let dst = create 10 in store16_unsafe dst 1 (load16_unsafe buf 1); b (equal buf dst);
 store16_unsafe dst 1 (text16_unsafe (to_string buf) 1); b (equal buf dst);
 store16_unsafe dst 0 (text16_unsafe raw 0); b (equal (sub dst 0 2) (sub (of_string raw) 0 2));
 check (fun () -> ignore (load16_safe bytes (-1)));
 check (fun () -> ignore (text16_safe raw 6));
 check (fun () -> store16_safe bytes 6 (65535));
 let buf = create 10 in store32_safe buf 1 (opaque (-2147483648l));
 let dst = create 10 in store32_safe dst 1 (load32_safe buf 1); b (equal buf dst);
 store32_safe dst 1 (text32_safe (to_string buf) 1); b (equal buf dst);
 store32_safe dst 0 (text32_safe raw 0); b (equal (sub dst 0 4) (sub (of_string raw) 0 4));
 let buf = create 10 in store32_unsafe buf 1 (opaque (-2147483648l));
 let dst = create 10 in store32_unsafe dst 1 (load32_unsafe buf 1); b (equal buf dst);
 store32_unsafe dst 1 (text32_unsafe (to_string buf) 1); b (equal buf dst);
 store32_unsafe dst 0 (text32_unsafe raw 0); b (equal (sub dst 0 4) (sub (of_string raw) 0 4));
 check (fun () -> ignore (load32_safe bytes (-1)));
 check (fun () -> ignore (text32_safe raw 4));
 check (fun () -> store32_safe bytes 4 (-2147483648l));
 let buf = create 10 in store64_safe buf 1 (opaque (-9223372036854775808L));
 let dst = create 10 in store64_safe dst 1 (load64_safe buf 1); b (equal buf dst);
 store64_safe dst 1 (text64_safe (to_string buf) 1); b (equal buf dst);
 store64_safe dst 0 (text64_safe (concat raw raw) 0); b (equal (sub dst 0 8) (sub (of_string (concat raw raw)) 0 8));
 let buf = create 10 in store64_unsafe buf 1 (opaque (-9223372036854775808L));
 let dst = create 10 in store64_unsafe dst 1 (load64_unsafe buf 1); b (equal buf dst);
 store64_unsafe dst 1 (text64_unsafe (to_string buf) 1); b (equal buf dst);
 store64_unsafe dst 0 (text64_unsafe (concat raw raw) 0); b (equal (sub dst 0 8) (sub (of_string (concat raw raw)) 0 8));
 check (fun () -> ignore (load64_safe bytes (-1)));
 check (fun () -> ignore (text64_safe raw 0));
 check (fun () -> store64_safe bytes 0 (-9223372036854775808L));
 ()

(* Unused checked reads must retain their observable exceptions through DCE. *)
external string_get : string -> int -> char = "%string_safe_get"
let empty_bytes = of_string ""
let () =
 (try let _unused = string_get "" 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = get empty_bytes 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = text16_safe "" 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = text32_safe "" 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = text64_safe "" 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = load16_safe empty_bytes 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = load32_safe empty_bytes 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = load64_safe empty_bytes 0 in print_endline "continued"
  with Invalid_argument msg -> print_endline msg);
 (try let _unused = create (-1) in print_endline "continued"
  with Invalid_argument msg -> print_endline msg)
