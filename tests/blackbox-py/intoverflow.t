SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/intoverflow.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let values = [2_147_483_647; 2_147_483_648; 2_147_483_649; -2_147_483_647; -2_147_483_648; -2_147_483_649; 0xFFFF_FFFF; -0xFFFF_FFFF; 0x1_0000_0000; -0x1_0000_0000]
  > let () = List.iter (fun x -> print_int x; print_newline ()) values
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  2147483647
  -2147483648
  -2147483647
  -2147483647
  -2147483648
  2147483647
  -1
  1
  0
  0
