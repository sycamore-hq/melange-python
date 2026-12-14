  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Recursive object/variant aliases and rectypes must terminate with a small OCaml
stack. A recursive edge must not hide a later JavaScript-only payload.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { OCAMLRUNPARAM=l=65536 melpy --color never --target python -I . -c "$1" > diagnostic 2>&1; test "$?" -eq 2 && grep '^File ' diagnostic && grep '^Error: not supported for --target python:' diagnostic; }

  $ cat > object_cycle.ml <<'ML'
  > type t = < next : t >
  > ML
  $ cp object_cycle.ml object_cycle_interface.mli
  $ OCAMLRUNPARAM=l=65536 melpy --target python -c object_cycle.ml
  $ OCAMLRUNPARAM=l=65536 melpy --target python -c object_cycle_interface.mli

  $ cat > variant_cycle.ml <<'ML'
  > type v = [ `Node of v ]
  > ML
  $ cp variant_cycle.ml variant_cycle_interface.mli
  $ OCAMLRUNPARAM=l=65536 melpy --target python -c variant_cycle.ml
  $ OCAMLRUNPARAM=l=65536 melpy --target python -c variant_cycle_interface.mli

  $ cat > rectypes_cycle.ml <<'ML'
  > type t = t list
  > ML
  $ cp rectypes_cycle.ml rectypes_cycle_interface.mli
  $ OCAMLRUNPARAM=l=65536 melpy --target python -rectypes -c rectypes_cycle.ml
  $ OCAMLRUNPARAM=l=65536 melpy --target python -rectypes -c rectypes_cycle_interface.mli

  $ cat > bad_object.ml <<'ML'
  > type t = < next : t; bad : int Js.nullable >
  > ML
  $ cp bad_object.ml bad_object_interface.mli
  $ reject bad_object.ml
  File "bad_object.ml", line 1, characters 9-44:
  Error: not supported for --target python: Js.nullable
  $ reject bad_object_interface.mli
  File "bad_object_interface.mli", line 1, characters 9-44:
  Error: not supported for --target python: Js.nullable

  $ cat > bad_variant.ml <<'ML'
  > type v = [ `Node of v | `Bad of int Js.nullable ]
  > ML
  $ cp bad_variant.ml bad_variant_interface.mli
  $ reject bad_variant.ml
  File "bad_variant.ml", line 1, characters 9-49:
  Error: not supported for --target python: Js.nullable
  $ reject bad_variant_interface.mli
  File "bad_variant_interface.mli", line 1, characters 9-49:
  Error: not supported for --target python: Js.nullable

Different instantiations of a previously visited alias still inspect arguments.

  $ cat > different_arguments.mli <<'ML'
  > type 'a node = < next : 'a node; value : 'a >
  > val pair : int node * int Js.nullable node
  > ML
  $ reject different_arguments.mli
  File "different_arguments.mli", line 2, characters 11-42:
  Error: not supported for --target python: Js.nullable

Imported cyclic manifests also retain their JavaScript-only payload checks.

  $ cat > foreign_cycle.mli <<'ML'
  > type t = < next : t; bad : int Js.nullable >
  > ML
  $ OCAMLRUNPARAM=l=65536 melpy --target js -c foreign_cycle.mli
  $ cat > use_cycle_interface.mli <<'ML'
  > val x : Foreign_cycle.t
  > ML
  $ reject use_cycle_interface.mli
  File "use_cycle_interface.mli", line 1, characters 8-23:
  Error: not supported for --target python: Js.nullable
  $ cat > use_cycle.ml <<'ML'
  > external load : unit -> Foreign_cycle.t = "%identity"
  > ML
  $ reject use_cycle.ml
  File "use_cycle.ml", line 1, characters 16-39:
  Error: not supported for --target python: Js.nullable
  $ cat > use_cycle.ml <<'ML'
  > module M = Foreign_cycle
  > ML
  $ reject use_cycle.ml
  File "use_cycle.ml", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable
