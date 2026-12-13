(* SPDX-License-Identifier: MIT *)
external upper : string -> string = "upper" [@@py.send]
external replace : string -> string -> string -> string = "replace" [@@mel.send]
external encode : string -> unit -> bytes = "encode" [@@py.send]
external hex : bytes -> string = "hex" [@@py.send]
external real_bit_length : int -> int = "bit_length" [@@py.send] [@@py.scope "real"]
let () =
  assert (upper "abc" = "ABC");
  assert (replace "abc" "b" "xy" = "axyc");
  assert (hex (encode "A" ()) = "41");
  assert (real_bit_length 8 = 4);
  let f = replace "abc" "b" in assert (f "z" = "azc");
  print_endline "ffi_send ok"
