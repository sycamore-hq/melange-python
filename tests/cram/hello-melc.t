melpy compiles print_endline to a runnable Python file.

  $ prefix=$(ocamlfind query melange); export MELANGELIB="$prefix/melange:$prefix/js/melange"
  $ printf 'let () = print_endline "hello"\n' > hello.ml
  $ melpy --target python -o hello.py hello.ml
  $ PYTHONPATH=../../runtime/python python3 hello.py
  hello
