SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/option-shape.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > module X = struct
  >   type 'a t = 'a option = None | Some of 'a
  > end
  > let () = match X.None with Some _ -> print_endline "A BUG!" | None -> print_endline "OK"
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  OK
