SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/using-stdlib.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let t = ["Hello"] |> List.map (fun greeting -> greeting)
  > let () = List.iter print_endline t
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  Hello
