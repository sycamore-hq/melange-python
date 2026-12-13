SPDX-License-Identifier: MIT

Reject JS operations before their constants can become indistinguishable from
OCaml None. Each case must still compile for the JavaScript target.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { melpy --target js -o probe.js probe.ml || return; melpy --target python -o probe.py probe.ml > diagnostic 2>&1; code=$?; test "$code" -eq 2 && grep 'File "probe.ml"' diagnostic && sed -n 's/^.*: melange-python:/Error: melange-python:/p' diagnostic; }
  $ for primitive in null undefined; do printf 'external value : int = "#%s"\nlet x = value\n' "$primitive" > probe.ml; reject; done
  File "probe.ml", line 2, characters 8-13:
  Error: melange-python: unsupported construct JavaScript null/undefined primitive #null
  File "probe.ml", line 2, characters 8-13:
  Error: melange-python: unsupported construct JavaScript null/undefined primitive #undefined

  $ for primitive in null_to_opt undefined_to_opt nullable_to_opt is_nullable; do printf 'external convert : int -> int option = "#%s"\nlet f x = convert x\n' "$primitive" > probe.ml; reject; done
  File "probe.ml", line 2, characters 10-19:
  Error: melange-python: unsupported construct JavaScript null/undefined primitive #null_to_opt
  File "probe.ml", line 2, characters 10-19:
  Error: melange-python: unsupported construct JavaScript null/undefined primitive #undefined_to_opt
  File "probe.ml", line 2, characters 10-19:
  Error: melange-python: unsupported construct JavaScript null/undefined primitive #nullable_to_opt
  File "probe.ml", line 2, characters 10-19:
  Error: melange-python: unsupported construct JavaScript null/undefined primitive #is_nullable
