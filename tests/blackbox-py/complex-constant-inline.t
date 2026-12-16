SPDX-License-Identifier: LGPL-2.1-or-later AND MIT
Upstream: compiler/test/blackbox-tests/complex-constant-inline.t

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > module Test1 = struct
  >   type status = Vacations of int | Sabbatical of int | Sick
  >   type person = Teacher of { age : int } | Student of { status : status }
  >   let person1 = Teacher { age = 12345 }
  >   let message =
  >     match person1 with
  >     | Student { status = Vacations _ | Sick } -> "a"
  >     | _ -> "b"
  > end
  > let () = print_endline Test1.message
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  b
