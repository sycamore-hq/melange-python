SPDX-License-Identifier: MIT

Python payloads retain literal strings and typecheck without Flow. Printing and
Python lexical containment checks belong to NAT-797.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > raw.ml <<'ML'
  > let answer : int = [%py.raw "1 + 2"]
  > let conditional : int = [%py.raw {|1 if ready else 0|}]
  > [%%py.raw "x = 1"]
  > [%%py.raw {|def f(x):
  >     return x + 1|}]
  > ML
  $ melpy -ppx melppx --target python --mel-cmi-only raw.ml

JS rejects Python raw before parsing Python as JavaScript.

  $ melpy -ppx melppx --target js --mel-cmi-only raw.ml
  File "raw.ml", line 1, characters 21-27:
  1 | let answer : int = [%py.raw "1 + 2"]
                           ^^^^^^
  Error: not supported for --target js: py.raw
  [2]
  $ cat > stmt.ml <<'ML'
  > [%%py.raw "x = 1 if ready else 0"]
  > ML
  $ melpy -ppx melppx --target js --mel-cmi-only stmt.ml
  File "stmt.ml", line 1, characters 0-34:
  1 | [%%py.raw "x = 1 if ready else 0"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target js: py.raw
  [2]

Python rejects even invalid JavaScript before Flow.

  $ cat > js.ml <<'ML'
  > let x = [%mel.raw "1 if ready else 0"]
  > ML
  $ melpy -ppx melppx --target python --mel-cmi-only js.ml
  File "js.ml", line 1, characters 10-17:
  1 | let x = [%mel.raw "1 if ready else 0"]
                ^^^^^^^
  Error: not supported for --target python: mel.raw
  [2]
  $ cat > js_stmt.ml <<'ML'
  > [%%mel.raw "1 if ready else 0"]
  > ML
  $ melpy -ppx melppx --target python --mel-cmi-only js_stmt.ml
  File "js_stmt.ml", line 1, characters 0-31:
  1 | [%%mel.raw "1 if ready else 0"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: mel.raw
  [2]

Standalone PPX selection defaults to JS, accepts Python explicitly, and preserves
provenance in separately preprocessed binary ASTs.

  $ melpy --as-pp raw.ml > raw.ast
  $ melppx --target python raw.ast raw.pp.ml
  $ melpy --target python --mel-cmi-only raw.pp.ml
  $ melpy --target js --mel-cmi-only raw.pp.ml
  File "raw.ml", line 1, characters 19-36:
  1 | let answer : int = [%py.raw "1 + 2"]
                         ^^^^^^^^^^^^^^^^^
  Error: not supported for --target js: py.raw
  [2]
  $ melppx --target js raw.ast js.pp.ml
  $ melpy --target js --mel-cmi-only js.pp.ml
  File "raw.ml", line 1, characters 21-27:
  1 | let answer : int = [%py.raw "1 + 2"]
                           ^^^^^^
  Error: not supported for --target js: py.raw
  [2]
  $ melppx raw.ast default.pp.ml
  $ melpy --target js --mel-cmi-only default.pp.ml
  File "raw.ml", line 1, characters 21-27:
  1 | let answer : int = [%py.raw "1 + 2"]
                           ^^^^^^
  Error: not supported for --target js: py.raw
  [2]
  $ melpy --target python --as-ppx raw.ast as_ppx.pp.ml
  $ melpy --target python --mel-cmi-only as_ppx.pp.ml
  $ melpy --target python -ppx 'melppx --target js' --mel-cmi-only raw.ml
  File "raw.ml", line 1, characters 0-36:
  1 | let answer : int = [%py.raw "1 + 2"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: PPX target mismatch: --target js conflicts with compiler target python
  [2]

The same context and provenance checks apply to interfaces, unused primitives,
and imported primitive values, before optimization can erase them.

  $ cat > raw_intf.mli <<'ML'
  > external raw : string -> int = "#py_raw_expr"
  > ML
  $ melpy --target python -ppx 'melppx --target js' raw_intf.mli
  File "raw_intf.mli", line 1, characters 0-45:
  1 | external raw : string -> int = "#py_raw_expr"
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: PPX target mismatch: --target js conflicts with compiler target python
  [2]
  $ melpy --target python raw_intf.mli
  $ melpy --target js raw_intf.mli
  File "raw_intf.mli", line 1, characters 0-45:
  1 | external raw : string -> int = "#py_raw_expr"
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target js: py.raw
  [2]
  $ cat > consumer.ml <<'ML'
  > let unused () = Raw_intf.raw "1 if ready else 0"
  > ML
  $ melpy --target python raw_intf.mli
  $ melpy --target js -I . --mel-cmi-only consumer.ml
  File "consumer.ml", line 1, characters 16-28:
  1 | let unused () = Raw_intf.raw "1 if ready else 0"
                      ^^^^^^^^^^^^
  Error: not supported for --target js: py.raw
  [2]
  $ cat > legacy.ml <<'ML'
  > external unused : string -> int = "#raw_expr"
  > ML
  $ melpy --target python --mel-cmi-only legacy.ml
  File "legacy.ml", line 1, characters 0-45:
  1 | external unused : string -> int = "#raw_expr"
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: mel.raw
  [2]

Literal payload and placement errors are located.

  $ cat > bad.ml <<'ML'
  > let x = [%py.raw ("1" ^ "2")]
  > ML
  $ melpy -ppx melppx --target python --mel-cmi-only bad.ml
  File "bad.ml", line 1, characters 8-29:
  1 | let x = [%py.raw ("1" ^ "2")]
              ^^^^^^^^^^^^^^^^^^^^^
  Error: py.raw expects exactly one literal string
  [2]
  $ cat > multi.ml <<'ML'
  > let x = [%py.raw "1";; "2"]
  > ML
  $ melpy -ppx melppx --target python --mel-cmi-only multi.ml
  File "multi.ml", line 1, characters 8-27:
  1 | let x = [%py.raw "1";; "2"]
              ^^^^^^^^^^^^^^^^^^^
  Error: py.raw expects exactly one literal string
  [2]
  $ cat > placement.mli <<'ML'
  > [%%py.raw "x = 1"]
  > ML
  $ melpy -ppx melppx --target python placement.mli
  File "placement.mli", line 1, characters 3-9:
  1 | [%%py.raw "x = 1"]
         ^^^^^^
  Error: Uninterpreted extension 'py.raw'.
  [2]

Full Python emission fails closed until the NAT-797 printer and containment
validator are implemented; the tagged Lam node survives preprocessing and typing.

  $ melpy -ppx melppx --target python raw.ml
  File "raw.ml", line 1, characters 19-36:
  1 | let answer : int = [%py.raw "1 + 2"]
                         ^^^^^^^^^^^^^^^^^
  Error: py.raw: Python emission is not implemented
  [2]

Legacy JS raw in a separately preprocessed AST cannot become Python raw.

  $ cat > valid_js.ml <<'ML'
  > let x : int = [%mel.raw "1 + 2"]
  > [%%mel.raw "var y = 3;"]
  > ML
  $ melpy --as-pp valid_js.ml > valid_js.ast
  $ melppx --target js valid_js.ast valid_js.pp.ml
  $ melpy --target python --mel-cmi-only valid_js.pp.ml
  File "valid_js.ml", line 1, characters 14-32:
  1 | let x : int = [%mel.raw "1 + 2"]
                    ^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: mel.raw
  [2]
