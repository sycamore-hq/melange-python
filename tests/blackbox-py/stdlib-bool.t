SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/stdlib-bool.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let () = Printf.printf "%d %d\n%b %b\n%d %d %d %d\n" (Bool.to_int false) (Bool.to_int true) (Bool.not false) (Bool.not true) (Bool.compare false true) (Bool.compare false false) (Bool.compare true true) (Bool.compare true false)
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  0 1
  true false
  -1 0 0 1
