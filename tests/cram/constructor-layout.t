  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Python rejects JavaScript constructor layouts before matching erases metadata.
The helper requires a compiler error, then prints its diagnostic.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { melpy --target python -I . -o layout.py layout.ml > diagnostic 2>&1; code=$?; test "$code" -eq 2 && sed -n 's/^.*: not supported for --target python:/Error: not supported for --target python:/p' diagnostic; }

Match-only three-way switches: block tag name, string and numeric constants.

  $ cat > layout.ml <<'ML'
  > type[@mel.tag "kind"] t = A of int | B of int | C of int
  > let f = function A n -> n | B n -> n + 1 | C n -> n + 2
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.tag

  $ cat > layout.ml <<'ML'
  > type t = A [@mel.as "foo"] | B | C
  > let f = function A -> 3 | B -> 8 | C -> 12
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.as

  $ cat > layout.ml <<'ML'
  > type t = A [@mel.as 10] | B | C
  > let f = function A -> 3 | B -> 8 | C -> 12
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.as

Two-case comparisons and single-constructor field reads also lose switch names.

  $ cat > layout.ml <<'ML'
  > type t = A [@mel.as "foo"] | B
  > let f = function A -> 3 | B -> 8
  > ML
  $ reject
  Error: not supported for --target python: mel.as

  $ cat > layout.ml <<'ML'
  > type[@mel.tag "kind"] t = A of int
  > let f = function A n -> n
  > ML
  $ reject
  Error: not supported for --target python: mel.tag

  $ cat > layout.ml <<'ML'
  > type t = A of int [@mel.as "foo"] | B of int
  > let f = function A n -> n | B n -> n + 1
  > ML
  $ reject
  Error: not supported for --target python: mel.as

Read/write inline records and type aliases must retain the same rejection.

  $ cat > layout.ml <<'ML'
  > type[@mel.tag "kind"] t = A of { mutable value : int }
  > let f = function A r -> r.value <- r.value + 1
  > ML
  $ reject
  Error: not supported for --target python: mel.tag

  $ cat > layout.ml <<'ML'
  > type t = A [@mel.as 10] | B | C
  > type alias = t
  > let f (x : alias) = match x with A -> 3 | B -> 8 | C -> 12
  > ML
  $ reject
  Error: not supported for --target python: mel.as

Imported type metadata is validated even when this unit declares no variant.

  $ cat > schema.ml <<'ML'
  > type[@mel.tag "kind"] t = A of int | B of int | C of int
  > ML
  $ melpy --target js -o schema.js schema.ml
  $ cat > layout.ml <<'ML'
  > let f (x : Schema.t) = match x with A n -> n | B n -> n + 1 | C n -> n + 2
  > ML
  $ reject
  Error: not supported for --target python: mel.tag

Instantiated and nested aliases, declaration attributes, and list-like names.

  $ cat > layout.ml <<'ML'
  > type t = A [@mel.as "foo"] | B | C
  > type 'a id = 'a
  > let f (x : t id) = match x with A -> 3 | B -> 8 | C -> 12
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.as

  $ cat > layout.ml <<'ML'
  > type[@mel.tag "kind"] t = A of int | B of int | C of int
  > type 'a id = 'a
  > let f (x : t id) = match x with A n -> n | B n -> n + 1 | C n -> n + 2
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.tag

  $ cat > layout.ml <<'ML'
  > type[@mel.tag "kind"] t = A | B
  > let f = function A -> 1 | B -> 2
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.tag

  $ cat > layout.ml <<'ML'
  > type t = [] [@mel.as "nil"] | (::) of int * t
  > let f = function [] -> 1 | _ :: _ -> 2
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.as

  $ cat > layout.ml <<'ML'
  > type t = A [@mel.as 10] | B | C
  > type 'a id = 'a
  > type 'a nested = 'a id id
  > let f (x : t nested id) = match x with A -> 3 | B -> 8 | C -> 12
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ reject
  Error: not supported for --target python: mel.as

Ordinary parameterized aliases still compile and dispatch correctly.

  $ cat > layout.ml <<'ML'
  > type t = A | B | C
  > type 'a id = 'a
  > type 'a nested = 'a id id
  > let f (x : t nested id) = match x with A -> 3 | B -> 8 | C -> 12
  > let () = print_endline (if f B = 8 then "alias" else "FAIL")
  > ML
  $ MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange" melpy --target js -o layout.js layout.ml
  $ melpy --target python -o layout.py layout.ml
  $ python3 layout.py
  alias
