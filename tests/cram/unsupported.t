Variant allocation still fails closed with a located error.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'type t = C of int\nlet make x = C x\n' > unsupported.ml
  $ melpy --target python -o unsupported.py unsupported.ml
  File "unsupported.ml", line 2, characters 13-16:
  2 | let make x = C x
                   ^^^
  Error: melange-python: unsupported construct Blk_constructor (reserved for NAT-774)
  [2]
