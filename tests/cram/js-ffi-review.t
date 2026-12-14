  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Independent-review regressions: declaration identity, signature publication,
uncurried provenance, and diagnostics for syntax arriving after the PPX.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { melpy --color never --target python --ppx melppx -I . -c "$1" > diagnostic 2>&1; test "$?" -eq 2 && grep '^File ' diagnostic && grep '^Error: not supported for --target python:' diagnostic; }

  $ cat > probe.ml <<'ML'
  > let x = Js.Nullable.return 42
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 8-26:
  Error: not supported for --target python: Js.Nullable.return

  $ cat > probe.ml <<'ML'
  > let x = Js.Null.return 42
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 8-22:
  Error: not supported for --target python: Js.Null.return

  $ cat > probe.ml <<'ML'
  > let x = Js.Undefined.return 42
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 8-27:
  Error: not supported for --target python: Js.Undefined.return

  $ cat > probe.ml <<'ML'
  > let x = Js.Json.string "test"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 8-22:
  Error: not supported for --target python: Js.Json.string

  $ cat > probe.ml <<'ML'
  > module J = Js
  > type t = int J.nullable
  > ML
  $ reject probe.ml
  File "probe.ml", line 2, characters 9-23:
  Error: not supported for --target python: J.nullable

  $ cat > probe.ml <<'ML'
  > open Js
  > type t = int nullable
  > ML
  $ reject probe.ml
  File "probe.ml", line 2, characters 9-21:
  Error: not supported for --target python: nullable

  $ cat > probe.ml <<'ML'
  > type t = (int -> int [@u])
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 21-25:
  Error: not supported for --target python: [@u]

  $ cat > probe.ml <<'ML'
  > let x = fun [@u] () -> 42
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 12-16:
  Error: not supported for --target python: [@u]

  $ cat > interface.mli <<'ML'
  > module J = Js
  > type t = int J.nullable
  > ML
  $ reject interface.mli
  File "interface.mli", line 2, characters 9-23:
  Error: not supported for --target python: J.nullable

  $ cat > interface.mli <<'ML'
  > open Js
  > type t = int nullable
  > ML
  $ reject interface.mli
  File "interface.mli", line 2, characters 9-21:
  Error: not supported for --target python: nullable

  $ cat > interface.mli <<'ML'
  > type t = (int -> int [@u])
  > ML
  $ reject interface.mli
  File "interface.mli", line 1, characters 21-25:
  Error: not supported for --target python: [@u]

A user module named Js is ordinary OCaml, in both source kinds.

  $ cat > shadow.ml <<'ML'
  > module Js = struct type 'a nullable = 'a let typeof x = x end
  > type t = int Js.nullable
  > let answer = Js.typeof 42
  > ML
  $ melpy --target python --ppx melppx -c shadow.ml
  $ cat > shadow_interface.mli <<'ML'
  > module Js : sig type 'a nullable = 'a val typeof : 'a -> 'a end
  > type t = int Js.nullable
  > ML
  $ melpy --target python --ppx melppx -c shadow_interface.mli

Separately preprocessed uncurried types and functions retain user locations.

  $ cat > uncurried.ml <<'ML'
  > type t = (int -> int [@u])
  > ML
  $ cp uncurried.ml uncurried_interface.mli
  $ melpy --target js --ppx melppx --as-pp --mel-syntax-only uncurried.ml > uncurried.ast
  $ melpy --color never --target python -c -impl uncurried.ast > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "uncurried.ml", line 1, characters 0-26:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: Js.Fn.arity1
  $ melpy --target js --ppx melppx --as-pp --mel-syntax-only uncurried_interface.mli > uncurried_interface.ast
  $ melpy --color never --target python -c -intf uncurried_interface.ast > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "uncurried_interface.mli", line 1, characters 0-26:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: Js.Fn.arity1
  $ cat > uncurried.ml <<'ML'
  > let x = fun [@u] () -> 42
  > ML
  $ melpy --target js --ppx melppx --as-pp --mel-syntax-only uncurried.ml > uncurried.ast
  $ melpy --color never --target python -c -impl uncurried.ast > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "uncurried.ml", line 1, characters 8-25:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: Js.Fn.arity0

Serialized attributes use the enclosing declaration location, including columns.

  $ cat > origin.ml <<'ML'
  > let a = 1
  > let b = 2
  > external o : x:int -> unit -> int = "" [@@mel.obj]
  > ML
  $ melpy --target js --ppx melppx --as-pp --mel-syntax-only origin.ml > origin.ast
  $ melpy --color never --target python -c -impl origin.ast > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "origin.ml", line 3, characters 0-50:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: Ffi_obj_create
  $ cat > origin.ml <<'ML'
  > let a = 1
  > let b = 2
  > external unused : int = "window"
  > ML
  $ melpy --target js --ppx melppx --as-pp --mel-syntax-only origin.ml > origin.ast
  $ melpy --color never --target python -c -impl origin.ast > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "origin.ml", line 3, characters 0-32:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: Pjs_call

Unknown extensions fail closed without a PPX and after an independent rewriter.

  $ cat > probe.ml <<'ML'
  > let x = [%mel.future_ext]
  > ML
  $ melpy --color never --target python -c probe.ml > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "probe.ml", line 1, characters 10-24:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: mel.future_ext
  $ cat > probe.ml <<'ML'
  > let x = [%review.future]
  > ML
  $ melpy --color never --target python --ppx melppx --ppx ../ppx_raw_driver/after.exe -c probe.ml > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "probe.ml", line 1, characters 10-23:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: mel.future_ext

Included signatures cannot publish JavaScript primitives or types.

  $ cat > f.mli <<'ML'
  > external typeof : int -> string = "#typeof"
  > ML
  $ melpy --target js -c f.mli
  $ cat > probe.ml <<'ML'
  > include F
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-9:
  Error: not supported for --target python: #typeof
  $ cat > interface.mli <<'ML'
  > include module type of F
  > ML
  $ reject interface.mli
  File "interface.mli", line 1, characters 0-24:
  Error: not supported for --target python: #typeof
  $ cat > f.mli <<'ML'
  > type t = { value : int Js.nullable }
  > ML
  $ melpy --target js -c f.mli
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-9:
  Error: not supported for --target python: Js.nullable
  $ reject interface.mli
  File "interface.mli", line 1, characters 0-24:
  Error: not supported for --target python: Js.nullable

Aliases in imported signatures still identify the original runtime declarations.

  $ cat > f.mli <<'ML'
  > module J = Js.Nullable
  > val identity : int -> int
  > type 'a alias = 'a Js.nullable
  > ML
  $ melpy --target js -c f.mli
  $ cat > probe.ml <<'ML'
  > let x = F.J.return 42
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 8-18:
  Error: not supported for --target python: F.J.return
  $ cat > interface.mli <<'ML'
  > module M : module type of F
  > ML
  $ reject interface.mli
  File "interface.mli", line 1, characters 11-27:
  Error: not supported for --target python: Js.Nullable.t

User-chosen compilation unit prefixes also carry no runtime authority.

  $ cat > js_custom.mli <<'ML'
  > type 'a nullable = 'a
  > external identity : 'a -> 'a = "%identity"
  > ML
  $ melpy --target js -c js_custom.mli
  $ cat > prefix.ml <<'ML'
  > type t = int Js_custom.nullable
  > let answer = Js_custom.identity 42
  > ML
  $ melpy --target python --ppx melppx -I . -c prefix.ml

Every extension context uses the same compiler-side check without a PPX.

  $ reject_plain () { melpy --color never --target python -c "$1" > diagnostic 2>&1; test "$?" -eq 2 && grep '^File ' diagnostic && grep '^Error: not supported for --target python:' diagnostic; }
  $ cat > probe.ml <<'ML'
  > [%%mel.future_ext]
  > ML
  $ reject_plain probe.ml
  File "probe.ml", line 1, characters 3-17:
  Error: not supported for --target python: mel.future_ext
  $ cat > probe.ml <<'ML'
  > type t = [%mel.future_ext]
  > ML
  $ reject_plain probe.ml
  File "probe.ml", line 1, characters 11-25:
  Error: not supported for --target python: mel.future_ext
  $ cat > probe.ml <<'ML'
  > let f = function [%mel.future_ext] -> ()
  > ML
  $ reject_plain probe.ml
  File "probe.ml", line 1, characters 19-33:
  Error: not supported for --target python: mel.future_ext
  $ cat > probe.ml <<'ML'
  > module M = [%mel.future_ext]
  > ML
  $ reject_plain probe.ml
  File "probe.ml", line 1, characters 13-27:
  Error: not supported for --target python: mel.future_ext
  $ cat > probe.ml <<'ML'
  > module type S = [%mel.future_ext]
  > ML
  $ reject_plain probe.ml
  File "probe.ml", line 1, characters 18-32:
  Error: not supported for --target python: mel.future_ext
  $ cat > interface.mli <<'ML'
  > [%%mel.future_ext]
  > ML
  $ reject_plain interface.mli
  File "interface.mli", line 1, characters 3-17:
  Error: not supported for --target python: mel.future_ext

An included JS external specification must fail at the include's location too.

  $ cat > f.mli <<'ML'
  > external window : int = "window"
  > ML
  $ melpy --target js --ppx melppx -c f.mli
  $ cat > probe.ml <<'ML'
  > include F
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-9:
  Error: not supported for --target python: Pjs_call
  $ cat > interface.mli <<'ML'
  > include module type of F
  > ML
  $ reject interface.mli
  File "interface.mli", line 1, characters 0-24:
  Error: not supported for --target python: Pjs_call
