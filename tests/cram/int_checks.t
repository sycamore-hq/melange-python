  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

Integer division honors the real command-line check flag. The default is checked.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > ints.ml <<'ML'
  > external opaque : 'a -> 'a = "%opaque"
  > let quotient = opaque 1 / opaque 0
  > let remainder = opaque 1 mod opaque 0
  > ML
  $ melpy --target python -o checked.py ints.ml
  $ python3 - <<'PY'
  > from melange_runtime.caml_int32 import CamlError
  > try:
  >     import checked
  > except CamlError:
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

Pisint passes through scope rewriting and automatic runtime imports.

  $ cat > immediates.ml <<'ML'
  > external opaque : 'a -> 'a = "%opaque"
  > external is_int : 'a -> bool = "%obj_is_int"
  > let integer = is_int (opaque 1)
  > let boolean = is_int (opaque true)
  > let string = is_int (opaque "s")
  > ML
  $ melpy --target python -o immediates.py immediates.ml
  $ python3 - <<'PY'
  > import immediates as i
  > assert (i.integer, i.boolean, i.string) == (True, False, False)
  > assert all(type(x) is bool for x in (i.integer, i.boolean, i.string))
  > print(i.integer, i.boolean, i.string)
  > PY
  True False False

Unchecked remainder composes with bitwise operations through JavaScript ToInt32.

  $ cat > nan_ops.ml <<'ML'
  > external opaque : 'a -> 'a = "%opaque"
  > let bitwise = (opaque 1 mod opaque 0) lor opaque 1
  > let addition = (opaque 1 mod opaque 0) + opaque 1
  > let division = (opaque 1 mod opaque 0) / opaque 2
  > ML
  $ melpy --target python -mel-no-check-div-by-zero -o nan_ops.py nan_ops.ml
  $ python3 - <<'PY'
  > import nan_ops as n
  > assert type(n.bitwise) is int and n.bitwise == 1
  > assert type(n.addition) is int and n.addition == 0
  > assert type(n.division) is int and n.division == 0
  > print('NaN integer coercion verified')
  > PY
  NaN integer coercion verified
