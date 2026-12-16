SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/stdlib-array.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let t = Array.create_float 10
  > let t2 = Array.init 10 Fun.id
  > let x = Array.append [|2|] [|3|]
  > let c = Array.concat [[|1|]; [|2|]]
  > let s = Array.sub c 1 1
  > let s2 = Array.copy s
  > let () = Array.fill s 0 1 42
  > let () = Printf.printf "%d %d %d %d %d\n" (Array.length t) t2.(9) x.(1) s.(0) s2.(0)
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  10 9 3 42 2
