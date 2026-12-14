  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Round-2 regressions: extension constructors, runtime authentication, standalone
interfaces and unchanged JavaScript CMI data.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { melpy --color never --target python --ppx melppx -I . -c "$1" > diagnostic 2>&1; test "$?" -eq 2 && grep '^File ' diagnostic && grep '^Error: not supported for --target python:' diagnostic; }

  $ cat > f.mli <<'ML'
  > exception E of int Js.nullable
  > ML
  $ melpy --target js -c f.mli
  $ cat > b.mli <<'ML'
  > include module type of F
  > ML
  $ reject b.mli
  File "b.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
  $ rm b.mli
  $ cat > b.ml <<'ML'
  > include F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ cat > b.ml <<'ML'
  > module M = F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-12:
  Error: not supported for --target python: Js.nullable
  $ reject f.mli
  File "f.mli", line 1, characters 15-30:
  Error: not supported for --target python: Js.nullable
  $ cp f.mli direct.ml
  $ reject direct.ml
  File "direct.ml", line 1, characters 15-30:
  Error: not supported for --target python: Js.nullable

  $ cat > f.mli <<'ML'
  > type t = ..
  > type t += C of int Js.nullable
  > ML
  $ melpy --target js -c f.mli
  $ cat > b.mli <<'ML'
  > include module type of F
  > ML
  $ reject b.mli
  File "b.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
  $ rm b.mli
  $ cat > b.ml <<'ML'
  > include F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ cat > b.ml <<'ML'
  > module M = F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-12:
  Error: not supported for --target python: Js.nullable
  $ reject f.mli
  File "f.mli", line 2, characters 15-30:
  Error: not supported for --target python: Js.nullable
  $ cp f.mli direct.ml
  $ reject direct.ml
  File "direct.ml", line 2, characters 15-30:
  Error: not supported for --target python: Js.nullable

  $ cat > f.mli <<'ML'
  > type _ t = ..
  > type _ t += C : int Js.nullable t
  > ML
  $ melpy --target js -c f.mli
  $ cat > b.mli <<'ML'
  > include module type of F
  > ML
  $ reject b.mli
  File "b.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
  $ rm b.mli
  $ cat > b.ml <<'ML'
  > include F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ cat > b.ml <<'ML'
  > module M = F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-12:
  Error: not supported for --target python: Js.nullable
  $ reject f.mli
  File "f.mli", line 2, characters 16-33:
  Error: not supported for --target python: Js.nullable
  $ cp f.mli direct.ml
  $ reject direct.ml
  File "direct.ml", line 2, characters 16-33:
  Error: not supported for --target python: Js.nullable

  $ cat > f.mli <<'ML'
  > type t = ..
  > type t += C of { value : int Js.nullable }
  > ML
  $ melpy --target js -c f.mli
  $ cat > b.mli <<'ML'
  > include module type of F
  > ML
  $ reject b.mli
  File "b.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
  $ rm b.mli
  $ cat > b.ml <<'ML'
  > include F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ cat > b.ml <<'ML'
  > module M = F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-12:
  Error: not supported for --target python: Js.nullable
  $ reject f.mli
  File "f.mli", line 2, characters 25-40:
  Error: not supported for --target python: Js.nullable
  $ cp f.mli direct.ml
  $ reject direct.ml
  File "direct.ml", line 2, characters 25-40:
  Error: not supported for --target python: Js.nullable

A separate compilation unit named Js is ordinary OCaml, too. Test after all
real runtime cases so no local CMI shadows the runtime for those assertions.

  $ cat > js.ml <<'ML'
  > let typeof x = x
  > ML
  $ melpy --target python -c js.ml
  $ cat > use.ml <<'ML'
  > let x = Js.typeof 42
  > ML
  $ melpy --target python -I . -c use.ml
  $ rm js.cmi

Missing Stdlib is a failed shim identity match, not an uncaught exception.

  $ cat > standalone.mli <<'ML'
  > val x : int
  > ML
  $ MELANGELIB= melpy --target python -nostdlib -nopervasives -c standalone.mli

Compare JS CMI bytes to the independently reconstructed main policy, then
compile a client against those bytes and recompile its dependency. Both must
remain compatible when another interface imports them together.

  $ cat > example.mli <<'ML'
  > type t = int
  > external window : int = "window"
  > ML
  $ cat > uses.mli <<'ML'
  > val b : Example.t
  > ML
  $ cat > both.mli <<'ML'
  > include module type of Example
  > include module type of Uses
  > ML
  $ melpy --target js --ppx melppx -I . -c example.mli
  $ ../../compiler/python-tests/ffi_payload_probe.exe --legacy-js-cmi example.cmi legacy.cmi
  $ cmp example.cmi legacy.cmi
  $ cp legacy.cmi example.cmi
  $ melpy --target js --ppx melppx -I . -c uses.mli
  $ melpy --target js --ppx melppx -I . -c example.mli
  $ cmp example.cmi legacy.cmi
  $ melpy --target js --ppx melppx -I . -c both.mli
