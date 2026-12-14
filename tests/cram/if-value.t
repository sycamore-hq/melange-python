  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

Check the generated forms for the golden conditional case.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cp ../golden/if_value/main.ml if_value.ml
  $ melpy --target python -o if_value.py if_value.ml
  $ python3 check_if_value.py if_value.py
  pure IfExp and effectful If result temporary verified
