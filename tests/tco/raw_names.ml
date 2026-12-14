(* SPDX-License-Identifier: MIT *)
(* Review reproducer: a raw global must survive dispatcher generation. *)
[%%py.raw "def _tco_dispatch(): return 42"]
let rec even n = n = 0 || odd (n - 1)
and odd n = n <> 0 && even (n - 1)
let () =
  assert (even 100000);
  let x : int = [%py.raw "_tco_dispatch()"] in print_int x
let () = print_newline ()

(* Raw expressions within both step bodies must resolve the user's globals,
   rather than driver parameters, result slots, or nested helper functions. *)
[%%py.raw "_tco_state, _tco_result, _tco_arg, _tco_step = 11, 12, 13, 14"]
let rec first n =
  let ok : bool = [%py.raw "(_tco_dispatch(), _tco_state, _tco_result, _tco_arg, _tco_step) == (42, 11, 12, 13, 14)"] in
  assert ok;
  if n = 0 then true else second (n - 1)
and second n =
  let ok : bool = [%py.raw "(_tco_dispatch(), _tco_state, _tco_result, _tco_arg, _tco_step) == (42, 11, 12, 13, 14)"] in
  assert ok;
  if n = 0 then false else first (n - 1)
let () =
  assert (first 100000);
  assert (not (second 100000));
  print_endline "raw names inside mutual steps: OK"
