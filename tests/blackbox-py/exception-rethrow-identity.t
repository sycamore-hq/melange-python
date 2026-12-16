SPDX-License-Identifier: MIT
Python regression: no corresponding file in the pinned upstream suite.

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > exception Custom of string
  > let original = Custom "payload"
  > let rethrow () = try raise original with e -> raise e
  > let () = try rethrow () with e ->
  >   Printf.printf "%b %b %b\n" (e == original) (Printexc.exn_slot_id e = Printexc.exn_slot_id original) (Printexc.to_string e = Printexc.to_string original)
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  true true true
