  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

Self tail calls disappear from the emitted loop. Protected calls still execute
inside their try block, where exceptions from the recursive call are caught.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > tail.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > let rec count n acc = if n = 0 then acc else count (n - 1) (acc + 1)
  > external opaque : 'a -> 'a = "%opaque"
  > let rec f n = if n = 0 then 42 else f (if opaque (n mod 2 = 0) then opaque (n - 1) else n - 1)
  > let rec multi n a b = if n = 0 then if a = 1 && b = 2 then 42 else 0 else multi (if opaque (n mod 2 = 0) then opaque (n - 1) else n - 1) (let y = if opaque (a = 1) then opaque b else b in y) (let z = if opaque (b = 2) then opaque a else a in z)
  > let rec caught n = if n = 0 then raise Not_found else try caught (n - 1) with Not_found -> 42
  > let () = print_endline (if count 10000 0 = 10000 && caught 5 = 42 && f 10000 = 42 && multi 10000 1 2 = 42 then "tail and try passed" else "FAIL")
  > ML
  $ melpy --target python -o tail.py tail.ml
  $ python3 - <<'PY'
  > import ast
  > tree = ast.parse(open("tail.py").read())
  > tree = next(n for n in tree.body if isinstance(n, ast.Try))
  > count = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "count")
  > assert isinstance(count.body[0], ast.While)
  > assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "count" for n in ast.walk(count))
  > for name in ("f", "multi"):
  >     fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
  >     assert isinstance(fn.body[0], ast.While)
  >     assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name for n in ast.walk(fn))
  > caught = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "caught")
  > protected = next(n for n in ast.walk(caught) if isinstance(n, ast.Try))
  > assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "caught" for stmt in protected.body for n in ast.walk(stmt))
  > print("loop has no self call; try retains self call")
  > PY
  loop has no self call; try retains self call
  $ python3 tail.py
  tail and try passed
