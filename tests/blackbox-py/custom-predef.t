SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/custom-predef.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > type t = A | true | false
  > let z : t = A
  > let x : t = true
  > let y : t = false
  > let t : bool = false
  > let () = print_endline (string_of_bool (z <> x && x <> y && not t))
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  true
