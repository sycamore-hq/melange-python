  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Python defaults to the OCaml unit name in the input directory.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > foo_bar.ml <<'ML'
  > let () = print_endline "named"
  > ML
  $ melpy --target python foo_bar.ml
  $ python3 -c 'import os; assert "Foo_bar.py" in os.listdir("."); assert "foo_bar.py" not in os.listdir(".")'
  $ python3 Foo_bar.py
  named
  $ mkdir sub
  $ cp foo_bar.ml sub/foo_bar.ml
  $ melpy --target python sub/foo_bar.ml
  $ python3 ../../scripts/install-python-runtime.py melange_runtime sub
  $ cp ../../stdlib-py/dist/*.py sub/
  $ python3 sub/Foo_bar.py
  named
  $ python3 -c 'import os; assert "Foo_bar.py" in os.listdir("sub"); assert "foo_bar.py" not in os.listdir("sub")'

Explicit output paths are preserved exactly and do not create the default.

  $ rm Foo_bar.py
  $ melpy --target python -o custom_out.py foo_bar.ml
  $ test -f custom_out.py && test ! -f Foo_bar.py
  $ python3 custom_out.py
  named
  $ mkdir out
  $ melpy --target python -o out/nested.py foo_bar.ml
  $ test -f out/nested.py && test ! -f Foo_bar.py
  $ python3 ../../scripts/install-python-runtime.py melange_runtime out
  $ cp ../../stdlib-py/dist/*.py out/
  $ python3 out/nested.py
  named
  $ melpy --target python -o out/no_extension foo_bar.ml
  $ test -f out/no_extension && test ! -f out/no_extension.py
  $ python3 out/no_extension
  named
  $ melpy --target python -o Foo_bar.py foo_bar.ml
  $ python3 Foo_bar.py
  named

-c and -impl use the same default; the npm module name does not rename units.

  $ rm Foo_bar.py
  $ melpy --target python -c foo_bar.ml
  $ test -f Foo_bar.py
  $ rm Foo_bar.py
  $ cp foo_bar.ml input.source
  $ melpy --target python -impl input.source
  $ python3 Input.py
  named
  $ melpy --target python --bs-module-name Different foo_bar.ml
  $ test -f Foo_bar.py && test ! -f Different.py

The existing -o - convention is a literal filename, not stdout.

  $ melpy --target python -o - foo_bar.ml
  $ test -f ./- && test ! -f ./-.py
  $ python3 ./-
  named

The JavaScript default still uses stdout, with explicit target producing identical output.

  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy foo_bar.ml > default.js
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js foo_bar.ml > explicit.js
  $ cmp default.js explicit.js
  $ test ! -f foo_bar.js
