Self tail calls disappear from the emitted loop. Protected calls still execute
inside their try block, where exceptions from the recursive call are caught.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > tail.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > let rec count n acc = if n = 0 then acc else count (n - 1) (acc + 1)
  > let rec caught n = if n = 0 then raise Not_found else try caught (n - 1) with Not_found -> 42
  > let () = print_endline (if count 10000 0 = 10000 && caught 5 = 42 then "tail and try passed" else "FAIL")
  > ML
  $ melpy --target python -o tail.py tail.ml
  $ python3 - <<'PY'
  > import ast
  > tree = ast.parse(open("tail.py").read())
  > count = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "count")
  > assert isinstance(count.body[0], ast.While)
  > assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "count" for n in ast.walk(count))
  > caught = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "caught")
  > protected = next(n for n in ast.walk(caught) if isinstance(n, ast.Try))
  > assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "caught" for stmt in protected.body for n in ast.walk(stmt))
  > print("loop has no self call; try retains self call")
  > PY
  loop has no self call; try retains self call
  $ PYTHONPATH=../../runtime/python python3 tail.py
  tail and try passed
