  $ cp ../../stdlib-py/dist/*.py .

--target accepts python and rejects an unknown name.

  $ melpy --target python --help >/dev/null
  $ melpy --target foo x.ml
  melc: invalid --target foo (expected javascript or python)
  [124]
