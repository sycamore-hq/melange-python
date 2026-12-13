melpy compiles print_endline to a runnable Python file.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ printf 'let () = print_endline "hello"\n' > hello.ml
  $ melpy --target python -o hello.py hello.ml
  $ PYTHONPATH=../../runtime/python python3 hello.py
  hello
