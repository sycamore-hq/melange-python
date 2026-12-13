Integer division honors the real command-line check flag. The default is checked.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ export PYTHONPATH="$PWD/../../runtime/python"
  $ cat > ints.ml <<'ML'
  > external opaque : 'a -> 'a = "%opaque"
  > let quotient = opaque 1 / opaque 0
  > let remainder = opaque 1 mod opaque 0
  > ML
  $ melpy --target python -o checked.py ints.ml
  $ python3 - <<'PY'
  > from melange_runtime.caml_int32 import CamlDivisionByZero
  > try:
  >     import checked
  > except CamlDivisionByZero:
  >     print('checked Division_by_zero')
  > else:
  >     raise AssertionError('missing check')
  > PY
  checked Division_by_zero
  $ melpy --target python -mel-no-check-div-by-zero -o unchecked.py ints.ml
  $ python3 - <<'PY'
  > import math, unchecked
  > assert type(unchecked.quotient) is int and unchecked.quotient == 0
  > assert math.isnan(unchecked.remainder)
  > print('unchecked 0 and NaN')
  > PY
  unchecked 0 and NaN
