SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/syntactic-function-arity.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let sum = function a -> function b -> a + b
  > let sum2 = fun a -> fun b -> a + b
  > let sum3 = fun (a, b) -> fun c -> a + b + c
  > let sum4 = fun a -> fun b -> fun c -> a + b + c
  > let () = Printf.printf "%d %d %d %d\n" (sum 1 2) (sum2 1 2) (sum3 (1,2) 3) (sum4 1 2 3)
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  3 3 6 6
