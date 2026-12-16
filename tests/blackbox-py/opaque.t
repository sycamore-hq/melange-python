SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/opaque.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let pure x = x + 1
  > let x () = for _round = 1 to 10 do ignore (Sys.opaque_identity (pure 2)) done
  > let () = x (); print_int (pure 2); print_newline ()
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  3
