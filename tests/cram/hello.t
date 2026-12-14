  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

The Dune hello artifact prints hello.

  $ python3 ../../test/hello/dist/hello.py
  hello
