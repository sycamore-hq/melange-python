(* SPDX-License-Identifier: MIT *)
external hash : int -> int -> int -> 'a -> int = "caml_hash"
let show name f =
  print_string (name ^ ": ");
  (try print_endline (f ()) with Invalid_argument s -> print_endline s)
let cmp x y = string_of_int (compare x y)
let eq x y = string_of_bool (x = y)
let lt x y = string_of_bool (x < y)
let () =
  let x = Lazy.from_val 2 and y = Lazy.from_fun (fun () -> 3) in
  show "val < unforced" (fun () -> lt x y);
  show "val/unforced" (fun () -> cmp x y);
  show "unforced/val" (fun () -> cmp y x);
  show "same compare" (fun () -> cmp y y);
  show "same equal" (fun () -> eq y y);
  show "same less" (fun () -> lt y y);
  let z = Lazy.from_fun (fun () -> 3) in
  show "distinct compare" (fun () -> cmp y z);
  show "distinct equal" (fun () -> eq y z);
  let bad = Lazy.from_fun (fun () -> raise Not_found) in
  (try ignore (Lazy.force bad) with Not_found -> ());
  show "failed self" (fun () -> cmp bad bad);
  show "failed equal" (fun () -> eq bad bad);
  show "failed/unforced" (fun () -> cmp bad y);
  let forced = lazy (Sys.opaque_identity 1) in ignore (Lazy.force forced);
  show "forced/val" (fun () -> cmp forced (Lazy.from_val 1));
  show "forced equality" (fun () -> eq forced (Lazy.from_val 1));
  show "nested equality" (fun () -> eq (Lazy.from_val (Lazy.from_val 1)) (Lazy.from_val (Lazy.from_val 1)));
  List.iter (fun (name, value) -> show name (fun () -> string_of_int (hash 10 100 0 value)))
    ["from_val hash", Lazy.from_val 1; "forced hash", forced];
  show "nested hash" (fun () -> string_of_int (hash 10 100 0 (Lazy.from_val (Lazy.from_val 1))));
  show "unforced bounded hash" (fun () -> string_of_int (hash 10 0 0 y));
  show "failed bounded hash" (fun () -> string_of_int (hash 10 0 0 bad));
  show "empty hash" (fun () -> string_of_int (hash 0 100 0 y));
  show "bool < lazy" (fun () -> string_of_bool (Lazy.from_val true < Lazy.from_fun (fun () -> false)));
  show "float > lazy" (fun () -> string_of_bool (Lazy.from_val 1. > Lazy.from_fun (fun () -> 2.)));
  show "string > lazy" (fun () -> string_of_bool (Lazy.from_val "a" > Lazy.from_fun (fun () -> "b")))
