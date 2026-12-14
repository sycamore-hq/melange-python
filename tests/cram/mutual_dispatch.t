SPDX-License-Identifier: MIT

Mutual dispatch preserves wrappers, arity, frame depth, and the recursion limit.
The same program is native-crosschecked in golden/mutual_tail_calls.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ export PYTHONPATH="../../stdlib-py/dist:$PWD"
  $ cp ../tco/mutual.ml mutual.ml
  $ melpy --target python -o mutual.py mutual.ml
  $ python3 mutual.py
  mutual tail calls: OK
  $ python3 - <<'PY'
  > import sys, inspect
  > before = sys.getrecursionlimit()
  > import mutual
  > assert sys.getrecursionlimit() == before
  > assert len(inspect.signature(mutual.f).parameters) == 1
  > assert len(inspect.signature(mutual.g).parameters) == 2
  > assert len(inspect.signature(mutual.h).parameters) == 3
  > assert mutual.even(100000) is True
  > assert mutual.odd(100001) is True
  > for start in [2, 100000]:
  >     depths = set()
  >     calls = [0]
  >     def profile(frame, event, arg):
  >         if event == 'call' and frame.f_code.co_name.startswith('_mel_py_tco_step'):
  >             depth = 0
  >             while frame:
  >                 depth += 1
  >                 frame = frame.f_back
  >             depths.add(depth)
  >             calls[0] += 1
  >     sys.setprofile(profile)
  >     mutual.even(start)
  >     sys.setprofile(None)
  >     assert calls[0] == start + 1, calls
  >     assert len(depths) == 1, depths
  >     if start == 2:
  >         shallow = depths
  >     else:
  >         assert depths == shallow
  > assert sys.getrecursionlimit() == before
  > print('constant frame depth and callable arities: OK')
  > PY
  mutual tail calls: OK
  constant frame depth and callable arities: OK

Raw Python owns ordinary names, including the old TCO helper spellings.

  $ cp ../tco/raw_names.ml raw_names.ml
  $ melpy --target python -ppx melppx -o raw_names.py raw_names.ml
  $ python3 raw_names.py
  42
  raw names inside mutual steps: OK
