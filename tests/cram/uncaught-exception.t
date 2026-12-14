  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

Uncaught CamlError values are fatal only at the program entry point. Exact
stderr comparisons below also reject every Python traceback line.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > failing.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > let () = failwith "boom"
  > ML
  $ melpy --target python -o failing.py failing.ml
  $ python3 failing.py
  Fatal error: exception Failure("boom")
  [2]
  $ python3 - <<'PY'
  > from melange_runtime.caml_exceptions import CamlError
  > try:
  >     import failing
  > except CamlError as e:
  >     assert e.value['MEL_EXN_ID'] == 'Failure'
  >     assert e.value['_1'] == 'boom'
  >     print('import propagated CamlError')
  > else:
  >     raise AssertionError('import should raise')
  > PY
  import propagated CamlError

Compare direct execution to native OCaml 5.3.0 Printexc.to_string for every
predefined exception, user payloads and inline records. The native driver
registers a Printexc-based fatal handler without shifting probe.ml locations.
Assert status 2 and byte-for-byte stderr (including no traceback).

  $ cat > check.py <<'PYTEST'
  > # SPDX-License-Identifier: MIT
  > import os, pathlib, subprocess
  > pathlib.Path('driver.ml').write_text('(* SPDX-License-Identifier: MIT *)\nlet () = Printexc.set_uncaught_exception_handler (fun e _ -> prerr_endline ("Fatal error: exception " ^ Printexc.to_string e))\n')
  > expressions = ['failwith "boom"', 'raise Not_found', 'invalid_arg "bad"',
  >                'ignore (1 / 0)', 'assert false', 'raise Exit',
  >                'raise (Failure "\\255\\n\\\"")', 'raise End_of_file',
  >                'raise Stack_overflow', 'raise Out_of_memory',
  >                'raise Sys_blocked_io', 'raise (Sys_error "bad")',
  >                'raise (Match_failure ("f", 2, 3))',
  >                'raise (Undefined_recursive_module ("f", 2, 3))',
  >                'raise (E (7, "bad"))', 'raise (R {reason="bad"; number=7})']
  > definitions = 'exception E of int * string\nexception R of {reason: string; number: int}\n'
  > cases = [(definitions, e) for e in expressions]
  > cases.append(('exception E of [`Foo] * int option\n', 'raise (E (`Foo, None))'))
  > for declarations, expression in cases:
  >     pathlib.Path('probe.ml').write_text('(* SPDX-License-Identifier: MIT *)\n' + declarations + 'let () = ' + expression + '\n')
  >     subprocess.run(['melpy', '--target', 'python', '-o', 'probe.py', 'probe.ml'], check=True)
  >     subprocess.run(['ocamlc', '-w', '-a', '-o', 'native', 'driver.ml', 'probe.ml'], check=True)
  >     native = subprocess.run(['./native'], capture_output=True, env=dict(os.environ, OCAMLRUNPARAM='b=0'))
  >     python = subprocess.run(['python3', 'probe.py'], capture_output=True, env=dict(os.environ, PYTHONIOENCODING='ascii:strict'))
  >     assert native.returncode == python.returncode == 2, (expression, native, python)
  >     assert native.stderr == python.stderr, (expression, native.stderr, python.stderr)
  >     assert native.stdout == python.stdout == b''
  >     assert b'Traceback' not in python.stderr
  >     if '`Foo' in expression:
  >         assert python.stderr == b'Fatal error: exception Probe.E(3505894, 0)\n'
  > print(f'{len(cases)} native Printexc exception comparisons passed')
  > PYTEST
  $ python3 check.py
  17 native Printexc exception comparisons passed

Exports stay in module scope, and source bindings cannot shadow entry detection
or runtime helpers. A Python caller can still invoke exported functions.

  $ cat > exports.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > let __name__ = Sys.opaque_identity "source name"
  > let caml_exceptions = Sys.opaque_identity 7
  > let f x = if x then failwith "called" else caml_exceptions
  > let () = if caml_exceptions = 7 then print_endline __name__
  > ML
  $ melpy --target python -o exports.py exports.ml
  $ python3 exports.py
  source name
  $ python3 - <<'PY'
  > import exports
  > from melange_runtime.caml_exceptions import CamlError
  > assert exports.__name__ == 'exports'
  > assert exports.source__name__ == 'source name'
  > assert exports.caml_exceptions_ == 7
  > assert exports.f(False) == 7
  > try:
  >     exports.f(True)
  > except CamlError as e:
  >     assert e.value['_1'] == 'called'
  > else:
  >     raise AssertionError('call should raise')
  > PY
  source name

The handler ignores genuine Python errors and process control exceptions.
Use runpy with a supplied runtime helper to trigger each outside the OCaml FFI.

  $ python3 - <<'PY'
  > import runpy
  > import Stdlib
  > for error in (KeyboardInterrupt(), SystemExit(9), ValueError('bug')):
  >     def broken(*args):
  >         raise error
  >     Stdlib.failwith = broken
  >     try:
  >         runpy.run_path('failing.py', run_name='__main__')
  >     except BaseException as caught:
  >         assert caught is error
  >     else:
  >         raise AssertionError('exception swallowed')
  > print('Python errors and process control propagate')
  > PY
  Python errors and process control propagate
