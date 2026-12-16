SPDX-License-Identifier: MIT
Python regression: no corresponding file in the pinned upstream suite.

  $ . ./setup.sh
  $ cat > x.ml <<'EOF'
  > let z = -. (float_of_string "0.")
  > let () = print_endline (string_of_float z)
  > let () = print_endline (Printf.sprintf "%g %.1f %+.1f" z z z)
  > let () = print_endline (string_of_bool (1. /. z = neg_infinity))
  > EOF
  $ compile x.ml
  $ run_python X.py 2>&1
  -0.
  -0 -0.0 -0.0
  true
