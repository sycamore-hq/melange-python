List allocation remains reserved for NAT-776 and fails with a located error.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'let make x = x :: []\n' > unsupported.ml
  $ melpy --target python -o unsupported.py unsupported.ml
  File "unsupported.ml", line 1, characters 13-20:
  1 | let make x = x :: []
                   ^^^^^^^
  Error: melange-python: unsupported construct list constructor (reserved for NAT-776)
  [2]
