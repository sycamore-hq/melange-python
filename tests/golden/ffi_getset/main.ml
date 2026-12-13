(* SPDX-License-Identifier: MIT *)
type obj
external make : unit -> obj = "SimpleNamespace" [@@py.module "types"]
external set : obj -> int -> unit = "value" [@@py.set]
external get : obj -> int = "value" [@@py.get]
external set_child : obj -> obj -> unit = "child" [@@py.set]
external set_nested : obj -> int -> unit = "value" [@@py.set] [@@py.scope "child"]
external get_nested : obj -> int = "value" [@@py.get] [@@py.scope "child"]
let () =
  let o = make () in let c = make () in set_child o c;
  set o 1; assert (get o = 1);
  assert (set o 2 = ()); assert (get o = 2);
  let count = ref 0 in
  let recv () = assert (!count = 0); incr count; o in
  let value () = assert (!count = 1); incr count; 9 in
  set_nested (recv ()) (value ());
  assert (!count = 2); assert (get_nested o = 9);
  print_endline "ffi_getset ok"
