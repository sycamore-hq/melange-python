(* SPDX-License-Identifier: MIT *)
let rec direct n = if n = 0 then 0 else 1 + direct (n - 1)
let rec even n = if n = 0 then 0 else 1 + odd (n - 1)
and odd n = if n = 0 then 0 else 1 + even (n - 1)

let rec tail n acc = if n = 0 then acc else tail (n - 1) (acc + 1)
let rec tail_even n = if n = 0 then true else tail_odd (n - 1)
and tail_odd n = if n = 0 then false else tail_even (n - 1)

let check f =
  assert ((try ignore (f 100000); false with Stack_overflow -> true));
  assert ((try ignore (f 100000); false with _ -> true));
  assert ((try ignore (f 100000); "missing" with exn -> Printexc.to_string exn)
          = "Stack overflow")

let run () =
  check direct;
  check even;
  assert (tail 100000 0 = 100000);
  assert (tail_even 100000);
  print_endline "overflow"
