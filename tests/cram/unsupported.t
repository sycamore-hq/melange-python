ref is outside the M1 subset, so melpy reports a located error.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'let x = ref 0\n' > ref.ml
  $ melpy --target python -o ref.py ref.ml
  File "ref.ml", line 1, characters 8-13:
  1 | let x = ref 0
              ^^^^^
  Error: melange-python: unsupported construct makemutable
  [2]
