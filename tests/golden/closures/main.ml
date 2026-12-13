(* SPDX-License-Identifier: MIT *)
let report n =
  if n = 0 then print_endline "0" else
  if n = 1 then print_endline "1" else
  if n = 2 then print_endline "2" else
  if n = 3 then print_endline "3" else print_endline "4"
let () =
  let a = ref (fun () -> ()) in
  let b = ref (fun () -> ()) in
  let c = ref (fun () -> ()) in
  let d = ref (fun () -> ()) in
  let e = ref (fun () -> ()) in
  for i = 0 to 4 do
    let closure () = report i in
    if i = 0 then a := closure else
    if i = 1 then b := closure else
    if i = 2 then c := closure else
    if i = 3 then d := closure else e := closure
  done;
  !a (); !b (); !c (); !d (); !e ()
