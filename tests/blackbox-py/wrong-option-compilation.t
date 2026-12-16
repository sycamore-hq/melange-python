SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/wrong-option-compilation.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let foo a =
  >   let a = Some a in
  >   match a with
  >   | Some true -> "it's true"
  >   | _ -> "it's false"
  > let () = print_endline (foo false)
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  it's false
