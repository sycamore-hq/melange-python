Unsupported allocation still fails closed with a located error.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'let pair x = (x, x)\n' > unsupported.ml
  $ melpy --target python -o unsupported.py unsupported.ml
  File "unsupported.ml", line 1, characters 13-19:
  1 | let pair x = (x, x)
                   ^^^^^^
  Error: melange-python: unsupported construct makeblock
  [2]
