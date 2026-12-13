(* SPDX-License-Identifier: MIT *)
let module_cell = ref 0
let update () = incr module_cell
let outer seed =
  let cell = ref seed in
  let middle () =
    let inner () = incr cell in
    inner (); inner ()
  in
  middle ();
  let shadow () = let cell = ref 40 in incr cell; !cell in
  if shadow () = 41 then if !cell = seed + 2 then print_endline "nested and shadowed"
let () =
  update (); update ();
  if !module_cell = 2 then print_endline "module mutation";
  outer 3
