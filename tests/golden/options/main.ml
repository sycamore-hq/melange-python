(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let wrap x = Some x
let unwrap default = function None -> default | Some x -> x
let wrap_int (x : int) = Some x
let unwrap_int default = function None -> default | Some (x : int) -> x
let present = function None -> false | Some _ -> true
let check label b = print_endline (if b then label else "FAIL")
let caml_option = opaque 42
let () =
  check "none" ((if present (opaque None) then false else true));
  check "unit" (present (opaque (Some ())));
  check "some-none" (match opaque (Some None) with Some None -> true | _ -> false);
  check "some-some-int" (match opaque (Some (Some 1)) with Some (Some 1) -> true | _ -> false);
  check "some-some-unit" (match opaque (Some (Some ())) with Some (Some ()) -> true | _ -> false);
  check "some-some-none" (match opaque (Some (Some None)) with Some (Some None) -> true | _ -> false);
  check "three-some-none" (match opaque (Some (Some (Some None))) with Some (Some (Some None)) -> true | _ -> false);
  check "generic-none" ((if present (unwrap (Some 3) (wrap None)) then false else true));
  check "generic-unit" (present (unwrap None (wrap (Some ()))));
  check "generic-nested" (match unwrap None (wrap (wrap None)) with Some None -> true | _ -> false);
  check "specialized-int" (unwrap_int 0 (wrap_int (opaque 8)) = 8);
  check "specialized-unit" (unwrap () (wrap (opaque ())) == ());
  check "runtime-name" (caml_option = 42 && present (wrap None))
