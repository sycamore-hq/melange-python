(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let () = let _ = opaque 1 mod opaque 0 in print_endline "UNREACHABLE"
