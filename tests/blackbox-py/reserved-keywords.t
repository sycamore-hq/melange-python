SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/reserved-keywords.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > module Bun = struct let value = 42 end
  > let () = print_int Bun.value; print_newline ()
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  42
