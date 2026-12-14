  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

# SPDX-License-Identifier: MIT

A fresh source copy with Foo removed must fail in the compiler, rather than
reuse an interface or generated Python file from a previous build.

  $ export MELANGELIB="$PWD/../../stdlib-py/dist:$PWD/../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cp -R ../packages/three_modules broken
  $ rm broken/foo.ml broken/dune.inc
  $ rm -rf broken/dist broken/_py_*
  $ python3 ../../scripts/gen_py_rules.py broken
  $ test -f broken/dune.inc
  $ python3 -c 'from pathlib import Path; assert "_py_foo_ml" not in Path("broken/dune.inc").read_text()'
  $ cd broken
  $ melpy --target python -c bar.mli
  $ melpy --target python -I . bar.ml
  $ melpy --target python --color never -I . main.ml > compile.log 2>&1
  [2]
  $ sed -n 's/Unbound module "Foo"/Unbound module Foo/; /Error: Unbound module Foo/p' compile.log
  Error: Unbound module Foo
