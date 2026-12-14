  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

A saturated two-argument call uses the exported Python identifier directly.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > direct.ml <<'ML'
  > let f x y = print_endline "called"; x + y
  > let result = f 1 2
  > let () = if result = 3 then print_endline "direct 3"
  > ML
  $ melpy --target python -o direct.py direct.ml
  $ grep 'f(1, 2)' direct.py
      result = f(1, 2)
  $ grep -i curry direct.py
  [1]
  $ python3 direct.py
  called
  direct 3
