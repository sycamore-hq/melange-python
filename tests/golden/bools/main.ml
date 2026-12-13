(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
external compare_bool : bool -> bool -> int = "%compare"
external format : string -> int -> string = "caml_format_int"
let b x = print_endline (if x then "true" else "false")
let side () = print_endline "rhs"; true
let () =
 b (not (opaque true)); b (not (opaque false));
 b (opaque false && side ()); b (opaque true || side ());
 b (opaque true && side ()); b (opaque false || side ());
 b (opaque false && (let x = side () in x));
 b (opaque true || (let x = side () in x));
 b (opaque false && (raise Not_found));
 b (opaque true || (raise Not_found));
 b (opaque true && (try raise Not_found with Not_found -> side ()));
 b (opaque false || (let r = ref false in for _j = 0 to 1 do r := true done; !r));
 b (opaque false < opaque true); b (opaque true = opaque true);
 print_endline (format "%d" (compare_bool false true));
 print_endline (format "%d" (Char.code (opaque '\xff')));
 b (opaque 'a' < opaque 'b'); b (opaque 'A' = 'A')
