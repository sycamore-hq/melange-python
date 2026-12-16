SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/print-exn.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > exception Custom
  > let run f = try f () with exn -> Printexc.exn_slot_id exn
  > let () = Printf.printf "%b %b\n%s\n" (run (fun () -> raise Custom) = Printexc.exn_slot_id Custom) (Printexc.exn_slot_id Custom <> Printexc.exn_slot_id Not_found) (Printexc.exn_slot_name Not_found)
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  true true
  Not_found
