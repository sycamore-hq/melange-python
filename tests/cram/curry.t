  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

Unknown calls dispatch through Curry; a source export named curry stays safe.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > partial.ml <<'ML'
  > let curry a b c = a + b + c
  > let one f x = (Sys.opaque_identity f) x
  > let two f x y = (Sys.opaque_identity f) x y
  > let three f a b c = (Sys.opaque_identity f) a b c
  > let returning a = print_endline "returning"; fun b c -> a + b + c
  > let () = if one (two curry 1 2) 3 = 6 then if three returning 1 2 3 = 6 then print_endline "6"
  > ML
  $ melpy --target python -o partial.py partial.ml
  $ grep -o 'curry\._[123]' partial.py | sort -u
  curry._1
  curry._2
  curry._3
  $ grep 'curry_._arity' partial.py
      curry_._arity = 3
  $ python3 partial.py
  returning
  6

Every Curry entry point, including app for nine arguments, executes in the golden case.

  $ melpy --target python -o golden.py ../golden/partial_app/main.ml
  $ grep -o 'curry\._[1-8]\|curry\.app' golden.py | sort -u
  curry._1
  curry._2
  curry._3
  curry._4
  curry._5
  curry._6
  curry._7
  curry._8
  curry.app
