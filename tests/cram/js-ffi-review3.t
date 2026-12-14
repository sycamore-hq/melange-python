  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Round-3 regressions: constrained abstract parameters, imported class signatures,
and artifact publication after target validation.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { melpy --color never --target python --ppx melppx -I . -c "$1" > diagnostic 2>&1; test "$?" -eq 2 && grep '^File ' diagnostic && grep '^Error: not supported for --target python:' diagnostic; }

  $ cat > f.mli <<'ML'
  > type 'a t constraint 'a = int Js.nullable
  > ML
  $ melpy --target js -c f.mli
  $ cat > b.mli <<'ML'
  > include module type of F
  > ML
  $ reject b.mli
  File "b.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi
  $ rm b.mli
  $ cat > b.ml <<'ML'
  > include F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi && test ! -e b.cmt
  $ cat > b.ml <<'ML'
  > module M = F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-12:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi && test ! -e b.cmt

  $ cat > f.mli <<'ML'
  > class c : int Js.nullable -> object end
  > ML
  $ melpy --target js -c f.mli
  $ cat > b.mli <<'ML'
  > include module type of F
  > ML
  $ reject b.mli
  File "b.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi
  $ rm b.mli
  $ cat > b.ml <<'ML'
  > include F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi && test ! -e b.cmt
  $ cat > b.ml <<'ML'
  > module M = F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-12:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi && test ! -e b.cmt

  $ cat > f.mli <<'ML'
  > class type c = object method value : int Js.nullable end
  > ML
  $ melpy --target js -c f.mli
  $ cat > b.mli <<'ML'
  > include module type of F
  > ML
  $ reject b.mli
  File "b.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi
  $ rm b.mli
  $ cat > b.ml <<'ML'
  > include F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi && test ! -e b.cmt
  $ cat > b.ml <<'ML'
  > module M = F
  > ML
  $ reject b.ml
  File "b.ml", line 1, characters 0-12:
  Error: not supported for --target python: Js.nullable
  $ test ! -e b.cmi && test ! -e b.cmt

A clean rejected implementation must publish neither interface nor annotation.

  $ cat > probe.ml <<'ML'
  > let bad = Js.Nullable.return 42
  > let visible = 7
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 10-28:
  Error: not supported for --target python: Js.Nullable.return
  $ test ! -e probe.cmi && test ! -e probe.cmt

A rejected recompile must preserve both prior artifacts byte-for-byte.

  $ cat > probe.ml <<'ML'
  > let visible = 7
  > ML
  $ melpy --target python -c probe.ml
  $ test -f probe.cmi && test -f probe.cmt
  $ cp probe.cmi previous.cmi
  $ cp probe.cmt previous.cmt
  $ cat > probe.ml <<'ML'
  > let bad = Js.Nullable.return 42
  > let visible = 8
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 10-28:
  Error: not supported for --target python: Js.Nullable.return
  $ cmp probe.cmi previous.cmi
  $ cmp probe.cmt previous.cmt

The merged Python exception library remains a supported Python API.

  $ cat > py_exception.ml <<'ML'
  > type payload = Py.Exn.t
  > let name (error : payload) = Py.Exn.name error
  > let capture = function Py.Exn.Error error -> Some (name error) | _ -> None
  > ML
  $ melpy --target python -I ../../lib/py -c py_exception.ml
  $ cat > py_exception_interface.mli <<'ML'
  > module E : module type of Py.Exn
  > type payload = E.t
  > val name : payload -> string
  > ML
  $ melpy --target python -I ../../lib/py -c py_exception_interface.mli
