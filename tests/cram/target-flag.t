  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

--target accepts python and rejects an unknown name.

  $ melpy --target python --help >/dev/null
  $ melpy --target foo x.ml
  melpy: invalid --target foo (expected javascript or python)
  [124]
