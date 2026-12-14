  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Unknown Python runtime primitives fail closed; the JS target still accepts externals.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'external foo : int -> int = "my_unknown_prim_xyz"\nlet f x = foo x\n' > unknown.ml
  $ melpy --target python -o unknown.py unknown.ml 2> error.txt
  [2]
  $ cat error.txt
  File "unknown.ml", line 2, characters 10-15:
  2 | let f x = foo x
                ^^^^^
  Error: melange-python: unsupported Pccall primitive my_unknown_prim_xyz
  $ melpy --target js -o unknown.js unknown.ml 2>/dev/null
