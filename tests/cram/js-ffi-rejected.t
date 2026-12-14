  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Every major ADR 0004 rejection family is checked before optimization, including
unused declarations. Require exit 2, a location and the exact diagnostic body.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ reject () { melpy --color never --target python --ppx melppx -I . -c "$1" > diagnostic 2>&1; code=$?; test "$code" -eq 2 && grep '^File ' diagnostic && grep '^Error: not supported for --target python:' diagnostic; }

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.obj]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-46:
  Error: not supported for --target python: mel.obj

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.debugger]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-51:
  Error: not supported for --target python: mel.debugger

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.null]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-47:
  Error: not supported for --target python: mel.null

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.undefined]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-52:
  Error: not supported for --target python: mel.undefined

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.nullable]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-51:
  Error: not supported for --target python: mel.nullable

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.return]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.return

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.new]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-46:
  Error: not supported for --target python: mel.new

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.get_index]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-52:
  Error: not supported for --target python: mel.get_index

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.set_index]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-52:
  Error: not supported for --target python: mel.set_index

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.val]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-46:
  Error: not supported for --target python: mel.val

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.get]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-46:
  Error: not supported for --target python: mel.get

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.set]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-46:
  Error: not supported for --target python: mel.set

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.scope]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-48:
  Error: not supported for --target python: mel.scope

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.as]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-45:
  Error: not supported for --target python: mel.as

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.tag]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-46:
  Error: not supported for --target python: mel.tag

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.variadic]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-51:
  Error: not supported for --target python: mel.variadic

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.spread]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.spread

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.uncurry]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-50:
  Error: not supported for --target python: mel.uncurry

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.this]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-47:
  Error: not supported for --target python: mel.this

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.send.pipe]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-52:
  Error: not supported for --target python: mel.send.pipe

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.re]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-45:
  Error: not supported for --target python: mel.re

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.node]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-47:
  Error: not supported for --target python: mel.node

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.meth]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-47:
  Error: not supported for --target python: mel.meth

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.open]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-47:
  Error: not supported for --target python: mel.open

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.time]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-47:
  Error: not supported for --target python: mel.time

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.string]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.string

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.int]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-46:
  Error: not supported for --target python: mel.int

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.unwrap]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.unwrap

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.ignore]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.ignore

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.optional]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-51:
  Error: not supported for --target python: mel.optional

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.inline]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.inline

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.config]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.config

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "f" [@@mel.future]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 35-49:
  Error: not supported for --target python: mel.future

  $ cat > probe.ml <<'ML'
  > let x = [%mel.obj {a = 1}]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 10-17:
  Error: not supported for --target python: mel.obj

  $ cat > probe.ml <<'ML'
  > let x = fun a -> a##field
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 17-25:
  Error: not supported for --target python: ##

  $ cat > probe.ml <<'ML'
  > let x = fun a -> a##field #= 1
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 17-30:
  Error: not supported for --target python: #=

  $ cat > probe.ml <<'ML'
  > let x = [%mel.debugger]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 10-22:
  Error: not supported for --target python: mel.debugger

  $ cat > probe.ml <<'ML'
  > let x = [%mel.external window]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 10-22:
  Error: not supported for --target python: mel.external

  $ cat > probe.ml <<'ML'
  > let x = [%mel.raw "this is invalid JavaScript !!!"]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 10-17:
  Error: not supported for --target python: mel.raw

  $ cat > probe.ml <<'ML'
  > [%%mel.raw "this is invalid JavaScript !!!"]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 3-10:
  Error: not supported for --target python: mel.raw

  $ cat > probe.ml <<'ML'
  > let x = Js.null
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 8-15:
  Error: not supported for --target python: Js.null

  $ cat > probe.ml <<'ML'
  > let x = Js.undefined
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 8-20:
  Error: not supported for --target python: Js.undefined

  $ cat > probe.ml <<'ML'
  > type x = int Js.nullable
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 9-24:
  Error: not supported for --target python: Js.nullable

  $ cat > probe.ml <<'ML'
  > type x = int Js.null
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 9-20:
  Error: not supported for --target python: Js.null

  $ cat > probe.ml <<'ML'
  > type x = int Js.undefined
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 9-25:
  Error: not supported for --target python: Js.undefined

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#typeof"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-40:
  Error: not supported for --target python: #typeof

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#debugger"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-42:
  Error: not supported for --target python: #debugger

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "%js_typeof"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-43:
  Error: not supported for --target python: %js_typeof

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "%debugger"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-42:
  Error: not supported for --target python: %debugger

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#null"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-38:
  Error: not supported for --target python: #null

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#undefined"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-43:
  Error: not supported for --target python: #undefined

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#null_to_opt"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-45:
  Error: not supported for --target python: #null_to_opt

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#undefined_to_opt"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-50:
  Error: not supported for --target python: #undefined_to_opt

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#nullable_to_opt"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-49:
  Error: not supported for --target python: #nullable_to_opt

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#is_nullable"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-45:
  Error: not supported for --target python: #is_nullable

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#val_from_unnest_option"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-56:
  Error: not supported for --target python: #val_from_unnest_option

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#unsafe_downgrade"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-50:
  Error: not supported for --target python: #unsafe_downgrade

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#fn_mk"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-39:
  Error: not supported for --target python: #fn_mk

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#fn_method"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-43:
  Error: not supported for --target python: #fn_method

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#apply"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-39:
  Error: not supported for --target python: #apply

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#apply1"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-40:
  Error: not supported for --target python: #apply1

  $ cat > probe.ml <<'ML'
  > external unused : int -> int = "#function_length"
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 0-49:
  Error: not supported for --target python: #function_length

Parameter and result modifiers on accepted aliases and separate interfaces.

  $ cat > probe.ml <<'ML'
  > external unused : (int [@mel.string]) -> int = "f" [@@mel.module "math"]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 23-36:
  Error: not supported for --target python: mel.string
  $ cat > probe.ml <<'ML'
  > external unused : int -> (int [@mel.int]) = "f" [@@mel.send]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 30-40:
  Error: not supported for --target python: mel.int
  $ cp probe.ml probe.mli
  $ reject probe.mli
  File "probe.mli", line 1, characters 30-40:
  Error: not supported for --target python: mel.int
  $ cat > probe.mli <<'ML'
  > external unused : int -> int = "#typeof"
  > ML
  $ reject probe.mli
  File "probe.mli", line 1, characters 0-40:
  Error: not supported for --target python: #typeof

A JS PPX output retains JS provenance even when unused.

  $ cat > probe.ml <<'ML'
  > external unused : x:int -> unit -> int = "" [@@mel.obj]
  > ML
  $ melpy --target js --ppx melppx --as-pp --mel-syntax-only probe.ml > js.ast
  $ melpy --color never --target python -c -impl js.ast > diagnostic 2>&1; test "$?" -eq 2
  $ grep '^File ' diagnostic
  File "probe.ml", line 1, characters 0-55:
  $ grep '^Error: not supported for --target python:' diagnostic
  Error: not supported for --target python: Ffi_obj_create

Return conversion payloads fail before JS validation. Imported interfaces must
also fail before optimization can discard an unused binding.

  $ cat > probe.ml <<'ML'
  > external f : int -> int option = "f" [@@mel.module "math"] [@@mel.return null_to_opt]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 59-85:
  Error: not supported for --target python: mel.return
  $ cat > probe.ml <<'ML'
  > external f : int -> int option = "f" [@@mel.return undefined_to_opt]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 37-68:
  Error: not supported for --target python: mel.return
  $ cat > probe.ml <<'ML'
  > external f : int -> int option = "f" [@@mel.return {nullable}]
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 37-62:
  Error: not supported for --target python: mel.return
  $ rm -f probe.mli probe.cmi
  $ cat > foreign.mli <<'ML'
  > external typeof : int -> string = "#typeof"
  > ML
  $ melpy --target js -c foreign.mli
  $ cat > probe.ml <<'ML'
  > let unused () = Foreign.typeof 1
  > ML
  $ reject probe.ml
  File "probe.ml", line 1, characters 16-30:
  Error: not supported for --target python: #typeof
