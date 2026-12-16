SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/function-assignment-const.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let f x =
  >   let rec aux x k =
  >     match x with
  >     | 0 -> k 0
  >     | x -> aux (x - 1) (fun x -> x)
  >   in
  >   aux x (fun x -> x)
  > let _: int = f 3
  > let () = print_int (f 3); print_newline ()
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  0
