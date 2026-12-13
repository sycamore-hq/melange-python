(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
module Int64 = struct
  external add : int64 -> int64 -> int64 = "%int64_add"
  external sub : int64 -> int64 -> int64 = "%int64_sub"
  external mul : int64 -> int64 -> int64 = "%int64_mul"
  external div : int64 -> int64 -> int64 = "%int64_div"
  external rem : int64 -> int64 -> int64 = "%int64_mod"
  external neg : int64 -> int64 = "%int64_neg"
  external logand : int64 -> int64 -> int64 = "%int64_and"
  external logor : int64 -> int64 -> int64 = "%int64_or"
  external logxor : int64 -> int64 -> int64 = "%int64_xor"
  external shift_left : int64 -> int -> int64 = "%int64_lsl"
  external shift_right : int64 -> int -> int64 = "%int64_asr"
  external shift_right_logical : int64 -> int -> int64 = "%int64_lsr"
  external compare : int64 -> int64 -> int = "caml_int64_compare"
  external bits_of_float : float -> int64 = "caml_int64_bits_of_float"
  external float_of_bits : int64 -> float = "caml_int64_float_of_bits"
  external bswap : int64 -> int64 = "%bswap_int64"
  external format : string -> int64 -> string = "caml_int64_format"
  external of_int : int -> int64 = "%int64_of_int"
  external to_int : int64 -> int = "%int64_to_int"
  external of_float : float -> int64 = "caml_int64_of_float"
  external to_float : int64 -> float = "caml_int64_to_float"
  external of_int32 : int32 -> int64 = "%int64_of_int32"
  external to_int32 : int64 -> int32 = "%int64_to_int32"
  external of_nativeint : nativeint -> int64 = "%int64_of_nativeint"
  external to_nativeint : int64 -> nativeint = "%int64_to_nativeint"
  let to_string n = format "%d" n
end
external bswap32 : int32 -> int32 = "%bswap_int32"
external compare32 : int32 -> int32 -> int = "caml_int32_compare"
external bits32 : float -> int32 = "caml_int32_bits_of_float"
external float32 : int32 -> float = "caml_int32_float_of_bits"
external of_float32 : float -> int32 = "caml_int32_of_float"
external to_float32 : int32 -> float = "caml_int32_to_float"
module Array = struct
external make : int -> 'a -> 'a array = "caml_array_make"
external length : 'a array -> int = "%array_length"
external get : 'a array -> int -> 'a = "%array_safe_get"
external set : 'a array -> int -> 'a -> unit = "%array_safe_set"
external unsafe_sub : 'a array -> int -> int -> 'a array = "caml_array_sub"
(* Native caml_array_sub assumes the standard Array.sub range checks. *)
let sub a ofs len =
 if ofs < 0 || len < 0 || ofs > length a - len then invalid_arg "Array.sub"
 else unsafe_sub a ofs len
external append : 'a array -> 'a array -> 'a array = "caml_array_append"
external concat : 'a array list -> 'a array = "caml_array_concat"
external blit : 'a array -> int -> 'a array -> int -> int -> unit = "caml_array_blit"
external fill : 'a array -> int -> int -> 'a -> unit = "caml_array_fill"
end
external create_float : int -> float array = "caml_array_create_float"
external create_floatarray : int -> floatarray = "caml_floatarray_create"
external make_floatarray : int -> float -> floatarray = "caml_floatarray_make"
let check b = if b then print_endline "ok" else print_endline "FAIL"
let () =
 let hi = opaque 9223372036854775807L in
 let lo = opaque (-9223372036854775808L) in
 check (Int64.add hi 1L = lo);
 check (Int64.sub lo 1L = hi);
 check (Int64.neg lo = lo);
 check (Int64.mul hi 2L = -2L);
 check (Int64.div (-7L) 3L = -2L);
 check (Int64.div 7L (-3L) = -2L);
 check (Int64.rem (-7L) 3L = -1L);
 check (Int64.rem 7L (-3L) = 1L);
 check (Int64.div lo (-1L) = lo);
 check (Int64.rem lo (-1L) = 0L);
 check (try ignore (Int64.div hi (opaque 0L)); false with Division_by_zero -> true);
 check (try ignore (Int64.rem hi (opaque 0L)); false with Division_by_zero -> true);
 print_endline (Int64.to_string lo);
 print_endline (Int64.to_string hi);
 print_endline (Int64.to_string 0L);
 print_endline (Int64.to_string (-1L));
 check (Int64.shift_right_logical lo 1 = 4611686018427387904L);
 check (Int64.shift_right_logical (-1L) 60 = 15L);
 check (Int64.shift_right_logical lo 64 = lo);
 check (Int64.shift_left 1L 65 = 2L);
 check (Int64.shift_right lo 63 = -1L);
 check (Int64.logand (-1L) 15L = 15L);
 check (Int64.logor lo 15L = -9223372036854775793L);
 check (Int64.logxor (-1L) lo = hi);
 check (Int64.compare lo hi = -1);
 check (Int64.compare hi lo = 1);
 check (Int64.compare hi hi = 0);
 check (Int64.bits_of_float (-0.) = lo);
 check (Int64.float_of_bits 4607182418800017408L = 1.);
 check (Int64.bswap 72623859790382856L = 578437695752307201L);
 check (Int64.of_int (-42) = -42L);
 check (Int64.to_int 42L = 42);
 check (Int64.of_float (-3.75) = -3L);
 check (Int64.to_float (-42L) = -42.);
 check (Int64.of_int32 (-42l) = -42L);
 check (Int64.to_int32 4294967295L = -1l);
 check (Int64.of_nativeint (-42n) = -42L);
 check (Int64.to_nativeint 42L = 42n);
 check (lo < hi && lo <= hi && hi > lo && hi >= lo && hi <> lo && hi = hi);
 check (bswap32 16909060l = 67305985l);
 check (compare32 (-1l) 0l = -1);
 check (bits32 1. = 1065353216l);
 check (float32 1065353216l = 1.);
 check (of_float32 (-3.75) = -3l);
 check (to_float32 (-42l) = -42.);
 let a = [|1; 2; 3; 4|] in
 check (Array.length a = 4);
 Array.set a 0 9;
 check (Array.get a 0 = 9);
 check (try ignore (Array.get a (-1)); false with Invalid_argument s -> s = "index out of bounds");
 check (try Array.set a 4 0; false with Invalid_argument s -> s = "index out of bounds");
 check (try ignore (Array.make (-1) 0); false with Invalid_argument s -> s = "Array.make");
 let b = Array.sub a 1 2 in
 check (Array.get b 0 = 2);
 let c = Array.append b (Array.make 2 8) in
 check (Array.length c = 4);
 let d = Array.concat [a; [||]; b] in
 check (Array.length d = 6);
 Array.blit a 0 a 1 3;
 check (Array.get a 3 = 3);
 Array.blit a 1 a 0 3;
 check (Array.get a 0 = 9);
 Array.fill a 1 2 7;
 check (Array.get a 1 = 7 && Array.get a 2 = 7);
 check (Array.length [|1.; 2.|] = 2)

let () =
 print_endline (Int64.format "%Ld" (-9223372036854775808L));
 print_endline (Int64.format "%Li" (-42L));
 print_endline (Int64.format "%Lu" (-1L));
 print_endline (Int64.format "%Lx" (-1L));
 print_endline (Int64.format "%016LX" 42L);
 print_endline (Int64.format "%Lo" (-1L));
 print_endline (Int64.format "%ld" (-9223372036854775808L));
 print_endline (Int64.format "%nd" (-9223372036854775808L));
 check (try let _unused = create_float (-1) in false
        with Invalid_argument s -> s = "Float.Array.create");
 check (try let _unused = create_floatarray (-1) in false
        with Invalid_argument s -> s = "Float.Array.create");
 check (try let _unused = make_floatarray (-1) 0. in false
        with Invalid_argument s -> s = "Array.make");
 let arr = opaque [|1|] in
 check (try let _unused = arr.(99) in false
        with Invalid_argument s -> s = "index out of bounds");
 check (try let _unused = Int64.div 1L 0L in false
        with Division_by_zero -> true);
 check (try let _unused = Int64.rem 1L 0L in false
        with Division_by_zero -> true)

let () =
 check (try let _unused = Array.make (-1) 0 in false
        with Invalid_argument s -> s = "Array.make");
 check (try let _unused = Array.sub [|1|] 0 2 in false
        with Invalid_argument s -> s = "Array.sub")

let () =
 check (try let _unused = Int64.format "%0000000000000000000000000000d" 42L in false
        with Invalid_argument s -> s = "format_int: format too long")


external make_vect : int -> 'a -> 'a array = "caml_make_vect"
let () =
 check (try let _unused = make_vect (-1) 0 in false
        with Invalid_argument s -> s = "Array.make");
 let a = make_vect 3 7 in
 check (Array.length a = 3);
 check (a.(0) = 7 && a.(1) = 7 && a.(2) = 7)
