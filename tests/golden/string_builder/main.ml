(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
(* The builder below supplies only ASCII codes 65..69. *)
external ascii_char : int -> char = "%identity"
external length : string -> int = "%string_length"
external create : int -> bytes = "caml_create_bytes"
external set : bytes -> int -> char -> unit = "%bytes_safe_set"
external to_string : bytes -> string = "%bytes_to_string"
let build size f =
  let buffer = create size in
  for i = 0 to size - 1 do set buffer i (f i) done;
  to_string buffer
let slice s start count = build count (fun i -> s.[start + i])
let reverse s = build (length s) (fun i -> s.[length s - 1 - i])
let count predicate s =
  let total = ref 0 in
  for i = 0 to length s - 1 do if predicate s.[i] then incr total done; !total
let rec join sep = function
  | [] -> "" | [s] -> s | s :: rest -> s ^ sep ^ join sep rest
let classify = function
  | "" -> "empty" | "hello" -> "greeting" | "é雪" -> "utf8" | _ -> "other"
let () =
  let s = opaque "hello, world" and utf8 = opaque "é雪" in
  print_endline (join " | " [slice s 0 5; slice s 7 5; utf8]);
  print_endline ("reverse: " ^ reverse s);
  print_endline ("vowels: " ^ string_of_int (count (fun c -> c = 'e' || c = 'o') s));
  print_endline ("utf8 bytes: " ^ string_of_int (length utf8));
  print_endline ("first byte: " ^ string_of_int (Char.code utf8.[0]));
  print_endline ("utf8 slice: " ^ slice utf8 0 2);
  print_endline ("ascii: " ^ build 5 (fun i -> ascii_char (65 + i)));
  let rec labels = function [] -> () | x :: xs ->
    print_endline ("class: " ^ classify x); labels xs in
  labels [opaque ""; opaque "hello"; utf8; s];
  print_endline ("empty join=[" ^ join "," [] ^ "], empty reverse=[" ^ reverse "" ^ "]")
