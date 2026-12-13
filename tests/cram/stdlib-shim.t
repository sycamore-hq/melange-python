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

The typed Stdlib origin survives aliases and higher-order use; arbitrary JS
String calls fail closed despite having the same erased FFI specification.

  $ cat > conversions.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > module S = Stdlib
  > let f = S.string_of_int
  > let () = print_endline (string_of_int 42); print_endline ((Sys.opaque_identity f) 43)
  > ML
  $ melpy --target python -o conversions.py conversions.ml
  $ PYTHONPATH=../../runtime/python python3 conversions.py
  42
  43
  $ echo 'let s = Js.String.make "abc"' > js_string.ml
  $ melpy --target python -o js_string.py js_string.ml 2>&1 | tail -1
  Error: melange-python: unsupported construct String[js]

Inlined print_endline preserves bytes with strict ASCII stdout encoding.

  $ cat > raw.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > let () = print_endline "\255"
  > ML
  $ melpy --target python -o raw.py raw.ml
  $ PYTHONIOENCODING=ascii:strict PYTHONPATH=../../runtime/python python3 raw.py | od -An -t x1
   ff 0a
  $ cat > user_string.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > external convert : int -> string = "String"
  > let () = print_endline (convert 42)
  > ML
  $ melpy --target python -o user_string.py user_string.ml 2>&1 | tail -1
  Error: melange-python: unsupported Pccall primitive String
