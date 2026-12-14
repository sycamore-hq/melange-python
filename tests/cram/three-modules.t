  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

# SPDX-License-Identifier: MIT

The Dune-built output root runs with no PYTHONPATH and matches native OCaml.

  $ (cd ../packages/three_modules/dist && env -u PYTHONPATH python3 -m Main) > actual.stdout
  $ cat actual.stdout
  42
  $ cmp actual.stdout ../packages/three_modules/expected.stdout
  $ test -f ../packages/three_modules/dist/__init__.py
  $ test -d ../packages/three_modules/dist/melange_runtime
  $ (cd ../packages/three_modules/dist && env -u PYTHONPATH python3 - <<'PY')
  > from pathlib import Path
  > import Bar
  > import Foo
  > assert Bar.__all__ == ['add']
  > assert 'private_add' not in Bar.__all__
  > assert Foo.Apply(Bar).answer(None) == Foo.Applied.answer(None) == Foo.answer(None) == 42
  > source = Path('Foo.py').read_text()
  > assert 'Bar.add(20, 22)' in source
  > assert 'curry._2(Bar.add' not in source
  > PY
  $ mkdir native
  $ cp ../packages/three_modules/*.ml ../packages/three_modules/*.mli native/
  $ (cd native && ocamlc -o main bar.mli bar.ml foo.ml main.ml && ./main) > native.stdout
  $ cmp actual.stdout native.stdout
