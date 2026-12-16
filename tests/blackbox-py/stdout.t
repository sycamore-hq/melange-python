SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/stdout.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let () = Format.eprintf "hello, world@."
  > EOF
  $ compile_default x.ml
  $ run_python X.py 2>&1
  hello, world
