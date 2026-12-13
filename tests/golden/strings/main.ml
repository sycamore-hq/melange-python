(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
external length : string -> int = "%string_length"
external create : int -> bytes = "caml_create_bytes"
external blit : string -> int -> bytes -> int -> int -> unit = "caml_blit_string"
let of_string s = let b = create (length s) in blit s 0 b 0 (length s); b
external to_string : bytes -> string = "%bytes_to_string"
external set : bytes -> int -> char -> unit = "%bytes_safe_set"
external compare_string : string -> string -> int = "caml_string_compare"
external format : string -> int -> string = "caml_format_int"
let i x = print_endline (format "%d" x)
let b x = print_endline (if x then "true" else "false")
let bounds s n = try ignore s.[n]; print_endline "FAIL" with Invalid_argument msg -> print_endline msg
let () =
 let s = opaque "A\x00é\xff\x80\xed\xa0\x80\"\\\n" in
 i (length s); i (Char.code s.[0]); i (Char.code s.[2]); i (Char.code s.[3]);
 i (Char.code s.[4]); i (Char.code s.[5]); i (Char.code s.[6]);
 bounds s (-1); bounds s (length s);
 let bytes = of_string s in
 set bytes 0 'Z'; b (s.[0] = 'A'); b ((to_string bytes).[0] = 'Z');
 (try set bytes (-1) 'X' with Invalid_argument msg -> print_endline msg);
 (try set bytes (length s) 'X' with Invalid_argument msg -> print_endline msg);
 b (opaque "\xc3" ^ opaque "\xa9" = "é");
 b (opaque "abc" ^ opaque "def" = "abcdef");
 let x = opaque "\xff" and y = opaque "é" in
 b (x = y); b (x <> y); b (x < y); b (x <= y); b (x > y); b (x >= y);
 i (compare_string x y); i (compare_string "a" "ab");
 b (opaque "\x80" < opaque "\xc2\x80")

external unsafe_string_get : string -> int -> char = "%string_unsafe_get"
external unsafe_bytes_get : bytes -> int -> char = "%bytes_unsafe_get"
external unsafe_bytes_set : bytes -> int -> char -> unit = "%bytes_unsafe_set"
let () =
 let buf = of_string (opaque "az") in
 i (Char.code (unsafe_string_get (opaque "az") (opaque 1)));
 i (Char.code (unsafe_bytes_get buf (opaque 1)));
 unsafe_bytes_set buf (opaque 1) '!';
 b (unsafe_bytes_get buf (opaque 1) = '!')
