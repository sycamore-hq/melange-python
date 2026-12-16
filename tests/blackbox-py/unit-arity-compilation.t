SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/unit-arity-compilation.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let foo () =
  >   for _i = 0 to 2 do
  >     print_endline "Hello"
  >   done
  > let () = foo ()
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  Hello
  Hello
  Hello
