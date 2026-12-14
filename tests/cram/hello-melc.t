  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

melpy compiles print_endline to a runnable Python file.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'let () = print_endline "hello"\n' > hello.ml
  $ melpy --target python -o hello.py hello.ml
  $ python3 hello.py
  hello
