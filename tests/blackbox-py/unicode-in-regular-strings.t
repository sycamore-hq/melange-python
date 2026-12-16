SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/unicode-in-regular-strings.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let camel = "🐫"
  > let () = Printf.printf "Length of the string in bytes: %d\n" (String.length camel)
  > let () = for i = 0 to String.length camel - 1 do Printf.printf "Byte %d: 0x%X\n" i (Char.code camel.[i]) done
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  Length of the string in bytes: 4
  Byte 0: 0xF0
  Byte 1: 0x9F
  Byte 2: 0x90
  Byte 3: 0xAB
