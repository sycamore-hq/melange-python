  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Malformed float formats raise an OCaml exception through compiled code.
These unchecked C printf formats must not be executed by the native runtime.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > invalid_format.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > external format : string -> float -> string = "caml_format_float"
  > let run pattern =
  >   try print_endline (format pattern 1.)
  >   with Invalid_argument _ -> print_endline "caught Invalid_argument"
  > let () = run "%nf"; run "%Lf"; run "%llf"
  > ML
  $ melpy --target python -o invalid_format.py invalid_format.ml
  $ python3 invalid_format.py
  caught Invalid_argument
  caught Invalid_argument
  caught Invalid_argument
