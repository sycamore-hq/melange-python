  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

An unknown runtime primitive fails with a located error.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'external missing : int -> int = "caml_nat808_unsupported"\nlet value = missing 1\n' > unsupported.ml
  $ melpy --target python -o unsupported.py unsupported.ml
  File "unsupported.ml", line 2, characters 12-21:
  2 | let value = missing 1
                  ^^^^^^^^^
  Error: melange-python: unsupported Pccall primitive caml_nat808_unsupported
  [2]
