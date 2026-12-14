The synchronous Mt harness runs standalone and reports each case before exiting.

  $ unset PYTHONPATH
  $ cp ../mt-py/dist/*.py .
  $ export MELANGELIB="$(pwd)/../mt-py/dist:$(pwd)/../../stdlib-py/dist"
  $ echo 'let () = Mt.from_pair_suites "passing" ["equal", fun () -> Mt.Eq (1, 1)]' > pass.ml
  $ melpy --target python -o Pass.py pass.ml
  $ python3 Pass.py
  PASS equal
  $ echo 'let () = Mt.from_pair_suites "failing" ["unequal", fun () -> Mt.Eq (1, 2)]' > fail.ml
  $ melpy --target python -o Fail.py fail.ml
  $ python3 Fail.py
  FAIL unequal: 1 vs 2
  [1]
  $ cat > mixed.ml <<'ML'
  > let () = Mt.from_pair_suites "mixed" [
  >   "before", (fun () -> Mt.Ok true);
  >   "failure", (fun () -> Mt.Eq (1, 2));
  >   "after", (fun () -> Mt.Ok true)]
  > ML
  $ melpy --target python -o Mixed.py mixed.ml
  $ python3 Mixed.py
  PASS before
  FAIL failure: 1 vs 2
  PASS after
  [1]

Promise suites fail at the OCaml interface boundary.

  $ echo 'let () = Mt.from_promise_suites "unsupported" []' > promise.ml
  $ melpy --target python -o Promise.py promise.ml 2>error.txt
  [2]
  $ tail -1 error.txt
  Error: Unbound value Mt.from_promise_suites
