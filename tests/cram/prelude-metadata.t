  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/
  $ export MELANGELIB="../../stdlib-py/dist"

Staged prelude modules retain their matching metadata and direct calls.

  $ cat > direct.ml <<'ML'
  > let f a b = Pair.map_fst a b
  > let () = print_int (fst (f succ (1, 2))); print_newline ()
  > ML
  $ melpy --target python -o Direct.py direct.ml
  $ python3 - <<'PY'
  > import ast
  > tree = ast.parse(open('Direct.py').read())
  > calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
  > assert any(isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == 'Pair' and n.func.attr == 'map_fst' for n in calls)
  > assert not any(isinstance(n.func, ast.Attribute) and n.func.attr == '_2' and n.args and isinstance(n.args[0], ast.Attribute) and n.args[0].attr == 'map_fst' for n in calls)
  > print('direct call')
  > PY
  direct call
  $ python3 Direct.py
  2
