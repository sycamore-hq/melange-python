(* SPDX-License-Identifier: MIT *)
external hash : int -> int -> int -> 'a -> int = "caml_hash"
module type S = sig exception E end
exception Z = Not_found
exception A
module First = struct exception E = Z end
module Alias = struct exception E = Z end
module Second = struct exception E = A end
let pack x = Sys.opaque_identity x
let a = pack (module First : S)
let b = pack (module Alias : S)
let c = pack (module Second : S)
let h v = hash 10 100 0 v
let () = print_endline (string_of_bool (h a = h (ref Z)))
let () = print_endline (string_of_bool (a = b))
let () = print_int (compare a c); print_newline ()
