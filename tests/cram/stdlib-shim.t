The M2 prelude uses a compiler-owned alias and rejects unsupported fields.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > shim.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > module Original = Stdlib
  > let _mel_stdlib = 99
  > let bound = Original.abs
  > module Stdlib = Original
  > let () = print_int (bound (-5)); print_newline (); print_int (Stdlib.abs (-8)); print_newline (); print_int _mel_stdlib; print_newline ()
  > let () = print_int Original.max_int; print_newline (); print_int Original.min_int; print_newline ()
  > ML
  $ melpy --target python -o shim.py shim.ml
  $ grep 'from melange_runtime.shim' shim.py | sort -u
  from melange_runtime.shim import Stdlib as _mel_stdlib
  $ PYTHONPATH=../../runtime/python python3 shim.py
  5
  8
  99
  2147483647
  -2147483648
  $ echo 'let f = Stdlib.read_line' > unknown.ml
  $ melpy --target python -o unknown.py unknown.ml 2>&1 | tail -1
  Error: melange-python: unsupported construct Stdlib.read_line (not in the M2 shim)
