  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Reject JS operations before their constants can become indistinguishable from
OCaml None. Each case must still compile for the JavaScript target.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { melpy --target js -o probe.js probe.ml || return; melpy --color never --target python -o probe.py probe.ml > diagnostic 2>&1; code=$?; test "$code" -eq 2 && grep 'File "probe.ml"' diagnostic && grep '^Error: not supported for --target python:' diagnostic; }
  $ for primitive in null undefined; do printf 'external value : int = "#%s"\nlet x = value\n' "$primitive" > probe.ml; reject; done
  File "probe.ml", line 1, characters 0-30:
  Error: not supported for --target python: #null
  File "probe.ml", line 1, characters 0-35:
  Error: not supported for --target python: #undefined

  $ for primitive in null_to_opt undefined_to_opt nullable_to_opt is_nullable; do printf 'external convert : int -> int option = "#%s"\nlet f x = convert x\n' "$primitive" > probe.ml; reject; done
  File "probe.ml", line 1, characters 0-53:
  Error: not supported for --target python: #null_to_opt
  File "probe.ml", line 1, characters 0-58:
  Error: not supported for --target python: #undefined_to_opt
  File "probe.ml", line 1, characters 0-57:
  Error: not supported for --target python: #nullable_to_opt
  File "probe.ml", line 1, characters 0-53:
  Error: not supported for --target python: #is_nullable
