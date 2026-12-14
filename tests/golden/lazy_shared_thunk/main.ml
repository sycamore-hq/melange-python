(* SPDX-License-Identifier: MIT *)
let f () = Sys.opaque_identity 1
let g () = Sys.opaque_identity 2
let show label fn =
  print_string (label ^ ": ");
  try print_endline (fn ()) with Invalid_argument text -> print_endline text
let () =
  let x = Lazy.from_fun f and y = Lazy.from_fun f in
  show "physical" (fun () -> string_of_bool (x == y));
  show "total" (fun () -> string_of_int (compare x y));
  show "equal" (fun () -> string_of_bool (x = y));
  show "less" (fun () -> string_of_bool (x < y));
  show "distinct thunk" (fun () -> string_of_int (compare (Lazy.from_fun f) (Lazy.from_fun g)));
  show "force" (fun () -> string_of_int (Lazy.force x));
  show "other remains unforced" (fun () -> string_of_bool (not (Lazy.is_val y)))
