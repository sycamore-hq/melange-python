Unknown calls remain outside the direct-call subset, with a located error.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'let apply f x = f x\n' > unknown.ml
  $ melpy --target python -o unknown.py unknown.ml
  File "unknown.ml", line 1, characters 16-19:
  1 | let apply f x = f x
                      ^^^
  Error: melange-python: unsupported construct Lapply (Curry runtime required: NAT-771)
  [2]
