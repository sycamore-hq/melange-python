Python FFI declarations and target provenance (SPDX-License-Identifier: MIT).

  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/
  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > bindings.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > type obj
  > external sqrt : float -> float = "sqrt" [@@py.module "math"]
  > external value : float = "pi" [@@py.module "math"]
  > external dotted : string -> string = "join" [@@py.module "os.path"]
  > external scoped : string -> string = "join" [@@py.module "os"] [@@py.scope "path"]
  > external global : string -> string = "read" [@@py.scope ("service", "cache")]
  > external send : obj -> int -> unit = "send" [@@py.send] [@@py.scope "client"]
  > external get : obj -> int = "width" [@@py.get] [@@py.scope "client"]
  > external set : obj -> int -> unit = "width" [@@py.set] [@@py.scope "client"]
  > external alias_module : float -> float = "sqrt" [@@mel.module "math"]
  > external alias_send : obj -> int -> unit = "send" [@@mel.send]
  > external mixed_module : float -> float = "sqrt" [@@py.module "math"] [@@mel.module "math"]
  > external mixed_send : obj -> int -> unit = "send" [@@py.send] [@@mel.send]
  > external unicode : int -> int = "π" [@@py.module "πακέτο.μέλος"] [@@py.scope ("κλάση", "δ") ]
  > external fallback : float -> float = "" [@@py.module "math"]
  > ML
  $ melpy --target python --ppx melppx -c bindings.ml
  $ cp bindings.ml interface.mli
  $ melpy --target python --ppx melppx -c interface.mli

Standalone PPX input has no compiler context. Explicit selection and the JS
fallback are both exercised before any external handling.

  $ melpy --target python --alert -unprocessed --mel-syntax-only --as-pp bindings.ml > input.ast
  $ melppx --target python input.ast python.ast
  $ melppx --target js input.ast js.ast
  $ melpy --target js -c -impl js.ast 2>&1 | tail -1
  Error: not supported for --target js: py.module
  $ melppx input.ast default.ast
  $ melpy --target js -c -impl default.ast 2>&1 | tail -1
  Error: not supported for --target js: py.module
  $ melpy --target js --ppx melppx -c -impl python.ast 2>&1 | tail -1
  Error: Python FFI is not supported for --target js
  $ melpy --target python --ppx 'melppx --target js' -c bindings.ml 2>&1 | tail -1
  Error: PPX target mismatch: --target js conflicts with compiler target python
  $ melpy --target python --ppx 'melc --as-ppx' -c bindings.ml

Malformed arguments retain Python attribute names in located errors.

  $ reject () { printf '%s\n' "$1" > bad.ml; melpy --target python --ppx melppx -c bad.ml > error 2>&1; cat error; }
  $ reject 'external f : int -> int = "f" [@@py.module ""]'
  File "bad.ml", line 1, characters 0-46:
  1 | external f : int -> int = "f" [@@py.module ""]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module]'
  File "bad.ml", line 1, characters 0-43:
  1 | external f : int -> int = "f" [@@py.module]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a single string
  $ reject 'external f : int -> int = "f" [@@py.module ("math", "hint")]'
  File "bad.ml", line 1, characters 0-60:
  1 | external f : int -> int = "f" [@@py.module ("math", "hint")]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a single string
  $ reject 'external f : int -> int = "f" [@@py.module ".math"]'
  File "bad.ml", line 1, characters 0-51:
  1 | external f : int -> int = "f" [@@py.module ".math"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "foo/bar"]'
  File "bad.ml", line 1, characters 0-53:
  1 | external f : int -> int = "f" [@@py.module "foo/bar"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "@pkg/name"]'
  File "bad.ml", line 1, characters 0-55:
  1 | external f : int -> int = "f" [@@py.module "@pkg/name"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "a..b"]'
  File "bad.ml", line 1, characters 0-50:
  1 | external f : int -> int = "f" [@@py.module "a..b"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "class"]'
  File "bad.ml", line 1, characters 0-51:
  1 | external f : int -> int = "f" [@@py.module "class"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "class" [@@py.module "math"]'
  File "bad.ml", line 1, characters 0-54:
  1 | external f : int -> int = "class" [@@py.module "math"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a Python identifier member name
  $ reject 'external f : int -> int = "f" [@@py.scope "a.b"]'
  File "bad.ml", line 1, characters 0-48:
  1 | external f : int -> int = "f" [@@py.scope "a.b"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.scope: expected Python identifier components
  $ reject 'external f : int -> int = "f" [@@py.scope ()]'
  File "bad.ml", line 1, characters 0-45:
  1 | external f : int -> int = "f" [@@py.scope ()]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.scope: expected a single string
  $ reject 'external f : int -> int = "f" [@@py.scope ("a", 1)]'
  File "bad.ml", line 1, characters 0-51:
  1 | external f : int -> int = "f" [@@py.scope ("a", 1)]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.scope: expected Python identifier strings
  $ reject 'external f : int -> int = "f" [@@py.module "math"] [@@mel.module "os"]'
  File "bad.ml", line 1, characters 0-70:
  1 | external f : int -> int = "f" [@@py.module "math"] [@@mel.module "os"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: conflicting attributes
  $ reject 'external f : unit -> int = "f" [@@py.send]'
  File "bad.ml", line 1, characters 0-42:
  1 | external f : unit -> int = "f" [@@py.send]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: unit receiver is not supported
  $ reject 'external f : unit -> int = "f" [@@mel.send]'
  File "bad.ml", line 1, characters 0-43:
  1 | external f : unit -> int = "f" [@@mel.send]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: unit receiver is not supported
  $ reject 'external f : int -> int = "f" [@@py.send] [@@py.module "math"]'
  File "bad.ml", line 1, characters 0-62:
  1 | external f : int -> int = "f" [@@py.send] [@@py.module "math"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: cannot be combined with py.module
  $ reject 'external f : int -> int = "f" [@@py.get] [@@py.module "math"]'
  File "bad.ml", line 1, characters 0-61:
  1 | external f : int -> int = "f" [@@py.get] [@@py.module "math"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.get: cannot be combined with py.module
  $ reject 'external f : unit -> int = "f" [@@py.get]'
  File "bad.ml", line 1, characters 0-41:
  1 | external f : unit -> int = "f" [@@py.get]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.get: unit receiver is not supported
  $ reject 'external f : int = "f" [@@py.get]'
  File "bad.ml", line 1, characters 0-33:
  1 | external f : int = "f" [@@py.get]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.get: expected a receiver argument
  $ reject 'external f : int -> int -> int = "f" [@@py.set]'
  File "bad.ml", line 1, characters 0-47:
  1 | external f : int -> int -> int = "f" [@@py.set]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  $ reject 'external f : int -> unit = "f" [@@py.set]'
  File "bad.ml", line 1, characters 0-41:
  1 | external f : int -> unit = "f" [@@py.set]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  $ reject 'external f : unit -> int -> unit = "f" [@@py.set]'
  File "bad.ml", line 1, characters 0-49:
  1 | external f : unit -> int -> unit = "f" [@@py.set]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: unit receiver is not supported
  $ reject 'external f : int -> int = "f" [@@py.send "x"]'
  File "bad.ml", line 1, characters 0-45:
  1 | external f : int -> int = "f" [@@py.send "x"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: does not expect a payload
  $ reject 'external f : int -> int = "f" [@@py.get] [@@py.send]'
  File "bad.ml", line 1, characters 0-52:
  1 | external f : int -> int = "f" [@@py.get] [@@py.send]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: conflicting receiver operations
  $ reject 'external f : int -> int = "f" [@@py.new]'
  File "bad.ml", line 1, characters 30-40:
  1 | external f : int -> int = "f" [@@py.new]
                                    ^^^^^^^^^^
  Error: not supported for --target python: py.new
  $ reject 'external f : int -> int = "f" [@@py.as]'
  File "bad.ml", line 1, characters 30-39:
  1 | external f : int -> int = "f" [@@py.as]
                                    ^^^^^^^^^
  Error: not supported for --target python: py.as
  $ reject 'external f : int -> int = "f" [@@py.variadic]'
  File "bad.ml", line 1, characters 30-45:
  1 | external f : int -> int = "f" [@@py.variadic]
                                    ^^^^^^^^^^^^^^^
  Error: not supported for --target python: py.variadic
  $ reject 'external f : int -> int = "f" [@@py.this]'
  File "bad.ml", line 1, characters 30-41:
  1 | external f : int -> int = "f" [@@py.this]
                                    ^^^^^^^^^^^
  Error: not supported for --target python: py.this
  $ reject 'external f : int -> int = "f" [@@py.future]'
  File "bad.ml", line 1, characters 30-43:
  1 | external f : int -> int = "f" [@@py.future]
                                    ^^^^^^^^^^^^^
  Error: not supported for --target python: py.future
  $ reject 'external f : int -> int = "f" [@@mel.send.pipe]'
  File "bad.ml", line 1, characters 30-47:
  1 | external f : int -> int = "f" [@@mel.send.pipe]
                                    ^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: mel.send.pipe
  $ reject 'external f : int -> int = "f" [@@mel.this]'
  File "bad.ml", line 1, characters 30-42:
  1 | external f : int -> int = "f" [@@mel.this]
                                    ^^^^^^^^^^^^
  Error: not supported for --target python: mel.this
  $ reject 'external f : int -> int = "f" [@@mel.get]'
  File "bad.ml", line 1, characters 30-41:
  1 | external f : int -> int = "f" [@@mel.get]
                                    ^^^^^^^^^^^
  Error: not supported for --target python: mel.get
  $ reject 'external f : int -> int = "f" [@@mel.set]'
  File "bad.ml", line 1, characters 30-41:
  1 | external f : int -> int = "f" [@@mel.set]
                                    ^^^^^^^^^^^
  Error: not supported for --target python: mel.set
  $ reject 'external f : int -> int = "f" [@@mel.scope]'
  File "bad.ml", line 1, characters 30-43:
  1 | external f : int -> int = "f" [@@mel.scope]
                                    ^^^^^^^^^^^^^
  Error: not supported for --target python: mel.scope
  $ reject 'external f : int -> int = "f" [@@mel.variadic]'
  File "bad.ml", line 1, characters 30-46:
  1 | external f : int -> int = "f" [@@mel.variadic]
                                    ^^^^^^^^^^^^^^^^
  Error: not supported for --target python: mel.variadic
  $ reject 'external f : (int [@mel.this]) -> int = "f" [@@mel.send]'
  File "bad.ml", line 1, characters 18-29:
  1 | external f : (int [@mel.this]) -> int = "f" [@@mel.send]
                        ^^^^^^^^^^^
  Error: not supported for --target python: mel.this
  $ reject 'external f : (int [@py.this]) -> int = "f" [@@py.send]'
  File "bad.ml", line 1, characters 18-28:
  1 | external f : (int [@py.this]) -> int = "f" [@@py.send]
                        ^^^^^^^^^^
  Error: not supported for --target python: py.this
  $ reject 'external f : int -> (int [@mel.return nullable]) = "f" [@@mel.module "math"]'
  File "bad.ml", line 1, characters 25-47:
  1 | external f : int -> (int [@mel.return nullable]) = "f" [@@mel.module "math"]
                               ^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: mel.return

JS rejects Python attributes before malformed argument checks.

  $ printf '%s\n' 'external f : int -> int = "f" [@@py.module ""]' > wrong.ml
  $ melpy --target js --ppx melppx -c wrong.ml 2>&1 | tail -1
  Error: not supported for --target js: py.module

Python preprocessing rejects JS syntax before the JS parser/removal diagnostic.

  $ reject 'let x : int = [%mel.raw "1 if True else 0"]'
  File "bad.ml", line 1, characters 16-23:
  1 | let x : int = [%mel.raw "1 if True else 0"]
                      ^^^^^^^
  Error: not supported for --target python: mel.raw

Compiled interfaces retain the Python tag through direct, higher-order, and
partial applications. The JS frontend must reject each before JS emission.

  $ cat > foreign.mli <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > external sqrt : float -> float = "sqrt" [@@py.module "math"]
  > external binary : int -> int -> int = "binary" [@@py.module "math"]
  > ML
  $ melpy --target python --ppx melppx -c foreign.mli
  $ printf '%s\n' 'let x = Foreign.sqrt 4.' > direct.ml
  $ melpy --target js -I . -c direct.ml 2>&1 | tail -1
  Error: Python FFI is not supported for --target js
  $ printf '%s\n' 'let x = Sys.opaque_identity Foreign.sqrt' > higher.ml
  $ melpy --target js -I . -c higher.ml 2>&1 | tail -1
  Error: Python FFI is not supported for --target js
  $ printf '%s\n' 'let x = Foreign.binary 1' > partial.ml
  $ melpy --target js -I . -c partial.ml 2>&1 | tail -1
  Error: Python FFI is not supported for --target js

The as-ppx bridge also preserves interface target context.

  $ melpy --target python --ppx 'melc --as-ppx' -c interface.mli

Tagged preprocessed declarations are checked even without another PPX and when
unused, in implementations and interfaces.

  $ melpy --target js -c -impl python.ast 2>&1 | tail -1
  Error: Python FFI is not supported for --target js
  $ melpy --target python --ppx melppx --mel-syntax-only --as-pp interface.mli > interface.ast
  $ melpy --target js -c -intf interface.ast 2>&1 | tail -1
  Error: Python FFI is not supported for --target js
  $ printf '%s\n' 'external f : int -> int = "f" [@@mel.module "math"]' > legacy.ml
  $ melpy --target js --ppx melppx --mel-syntax-only --as-pp legacy.ml > legacy.ast
  $ melpy --target python -c -impl legacy.ast 2>&1 | tail -1
  Error: not supported for --target python: Pjs_call

Review regressions: legacy JS object externals fail before unused declarations
can disappear, and erased console/NaN specs cannot authenticate the M2 shim.

  $ cat > user_console.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > external log : string -> unit = "log" [@@mel.scope "console"]
  > let () = log "user supplied"
  > ML
  $ melpy --target js --ppx melppx --mel-syntax-only --as-pp user_console.ml > console.ast
  $ melpy --target python -impl console.ast -o console.py
  File "user_console.ml", line 2, characters 0-61:
  2 | external log : string -> unit = "log" [@@mel.scope "console"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: Pjs_call
  [2]
  $ printf '%s\n' 'external mk : x:int -> unit -> int = "" [@@mel.obj]' > object.ml
  $ cp object.ml object.mli
  $ melpy --target js --ppx melppx --mel-syntax-only --as-pp object.ml > object_ml.ast
  $ melpy --target js --ppx melppx --mel-syntax-only --as-pp object.mli > object_mli.ast
  $ melpy --target python -c -impl object_ml.ast
  File "object.ml", line 1, characters 0-51:
  1 | external mk : x:int -> unit -> int = "" [@@mel.obj]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: Ffi_obj_create
  [2]
  $ melpy --target python -c -intf object_mli.ast
  File "object.mli", line 1, characters 0-51:
  1 | external mk : x:int -> unit -> int = "" [@@mel.obj]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: Ffi_obj_create
  [2]

Resolved types, including aliases and shadowed unit, are checked in both forms.

  $ check_types () { rm -f resolved.mli resolved.cmi; printf '%s\n' "$1" > resolved.ml; melpy --target python --ppx melppx -c resolved.ml; cp resolved.ml resolved.mli; melpy --target python --ppx melppx -c resolved.mli; }
  $ check_types 'type unit = string external set : int -> int -> unit = "x" [@@py.set]'
  File "resolved.ml", line 1, characters 19-69:
  1 | type unit = string external set : int -> int -> unit = "x" [@@py.set]
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  File "resolved.mli", line 1, characters 19-69:
  1 | type unit = string external set : int -> int -> unit = "x" [@@py.set]
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  [2]
  $ check_types 'type u = unit external get : u -> int = "x" [@@py.get]'
  File "resolved.ml", line 1, characters 14-54:
  1 | type u = unit external get : u -> int = "x" [@@py.get]
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.get: unit receiver is not supported
  File "resolved.mli", line 1, characters 14-54:
  1 | type u = unit external get : u -> int = "x" [@@py.get]
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.get: unit receiver is not supported
  [2]
  $ check_types 'type u = unit external set : u -> int -> unit = "x" [@@py.set]'
  File "resolved.ml", line 1, characters 14-62:
  1 | type u = unit external set : u -> int -> unit = "x" [@@py.set]
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: unit receiver is not supported
  File "resolved.mli", line 1, characters 14-62:
  1 | type u = unit external set : u -> int -> unit = "x" [@@py.set]
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: unit receiver is not supported
  [2]
  $ check_types 'type u = unit external send : u -> int = "x" [@@py.send]'
  File "resolved.ml", line 1, characters 14-56:
  1 | type u = unit external send : u -> int = "x" [@@py.send]
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: unit receiver is not supported
  File "resolved.mli", line 1, characters 14-56:
  1 | type u = unit external send : u -> int = "x" [@@py.send]
                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: unit receiver is not supported
  [2]

Unicode punctuation, whitespace and malformed UTF-8 are rejected.

  $ reject 'external f : int -> int = "π!" [@@py.module "math"]'
  File "bad.ml", line 1, characters 0-52:
  1 | external f : int -> int = "π!" [@@py.module "math"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a Python identifier member name
  $ reject 'external f : int -> int = "π δ" [@@py.module "math"]'
  File "bad.ml", line 1, characters 0-54:
  1 | external f : int -> int = "π δ" [@@py.module "math"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a Python identifier member name
  $ reject 'external f : int -> int = "f" [@@py.module "π.δ!"]'
  File "bad.ml", line 1, characters 0-52:
  1 | external f : int -> int = "f" [@@py.module "π.δ!"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.scope "π δ"]'
  File "bad.ml", line 1, characters 0-50:
  1 | external f : int -> int = "f" [@@py.scope "π δ"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.scope: expected Python identifier components
  $ reject 'external f : int -> int = "\255" [@@py.module "math"]'
  File "bad.ml", line 1, characters 0-53:
  1 | external f : int -> int = "\255" [@@py.module "math"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.module: expected a Python identifier member name

A combined driver owns another preprocessor and generates JS-only extensions.
The generated extension must fail at the handler, before Flow sees its payload.

  $ printf '%s\n' 'let x : int = [%review.raw]' > generated.ml
  $ melpy --target python --ppx ../../compiler/python-tests/ppx_composition_driver.exe -c generated.ml
  File "generated.ml", line 1, characters 14-27:
  1 | let x : int = [%review.raw]
                    ^^^^^^^^^^^^^
  Error: not supported for --target python: mel.raw
  [2]
  $ melpy --target python --ppx ../../compiler/python-tests/ppx_composition_driver.exe -c interface.mli

as-ppx inherits and checks the target for both interfaces and implementations.

  $ melpy --target python --ppx 'melc --as-ppx --target js' -c bindings.ml
  File "bindings.ml", line 2, characters 0-8:
  2 | type obj
      ^^^^^^^^
  Error: PPX target mismatch: --target js conflicts with compiler target python
  [2]
  $ melpy --target python --ppx 'melc --as-ppx --target js' -c interface.mli
  File "interface.mli", line 2, characters 0-8:
  2 | type obj
      ^^^^^^^^
  Error: PPX target mismatch: --target js conflicts with compiler target python
  [2]

Compiled Stdlib declarations can be reexported through a separate interface.

  $ cat > standard.mli <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > include module type of Stdlib
  > ML
  $ melpy --target python -c standard.mli
  $ cat > standard_use.ml <<'ML'
  > (* SPDX-License-Identifier: MIT *)
  > let f = Sys.opaque_identity Standard.print_endline
  > let () = f "authenticated Stdlib"
  > let () = print_endline (string_of_bool (Standard.nan <> Standard.nan))
  > ML
  $ melpy --target python -I . -o standard_use.py standard_use.ml
  $ printf '%s\n' 'include Stdlib' > standard.ml
  $ melpy --target python -I . -o Standard.py standard.ml
  $ python3 standard_use.py
  authenticated Stdlib
  true
  $ printf '%s\n' 'external log : string -> unit = "log" [@@mel.scope "console"]' > user_import.mli
  $ melpy --target js --ppx melppx -c user_import.mli
  $ printf '%s\n' 'let f = Sys.opaque_identity User_import.log' > user_use.ml
  $ melpy --target python -I . -c user_use.ml
  File "user_use.ml", line 1, characters 28-43:
  1 | let f = Sys.opaque_identity User_import.log
                                  ^^^^^^^^^^^^^^^
  Error: not supported for --target python: Pjs_call
  [2]
  $ printf '%s\n' 'external value : float = "NaN" [@@mel.scope "Number"]' > user_nan.ml
  $ melpy --target js --ppx melppx --mel-syntax-only --as-pp user_nan.ml > nan.ast
  $ melpy --target python -c -impl nan.ast
  File "user_nan.ml", line 1, characters 0-53:
  1 | external value : float = "NaN" [@@mel.scope "Number"]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: not supported for --target python: Pjs_call
  [2]

Chained as-ppx bridges preserve outgoing target context on both source kinds.

  $ printf '%s\n' 'type t = int' > probe.ml
  $ cp probe.ml probe.mli
  $ melpy --target js --ppx 'melc --as-ppx --target python' --ppx 'melc --as-ppx' --mel-cmi-only probe.ml
  File "probe.ml", line 1, characters 0-12:
  1 | type t = int
      ^^^^^^^^^^^^
  Error: PPX target mismatch: --target python conflicts with compiler target js
  [2]
  $ melpy --target js --ppx 'melc --as-ppx --target python' --ppx 'melc --as-ppx' --mel-cmi-only probe.mli
  File "probe.mli", line 1, characters 0-12:
  1 | type t = int
      ^^^^^^^^^^^^
  Error: PPX target mismatch: --target python conflicts with compiler target js
  [2]

Setters require unit immediately after operand two, even through an alias to
an arrow. Getters may return a callable attribute and still have one operand.

  $ check_types 'type fn = int -> unit external f : int -> int -> fn = "f" [@@py.set]'
  File "resolved.ml", line 1, characters 22-68:
  1 | type fn = int -> unit external f : int -> int -> fn = "f" [@@py.set]
                            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  File "resolved.mli", line 1, characters 22-68:
  1 | type fn = int -> unit external f : int -> int -> fn = "f" [@@py.set]
                            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  [2]

Published CMI payloads, primitive arities and unit conversions use resolved
types in implementations and interfaces, including labelled/optional unit.

  $ export PROBE=../../compiler/python-tests/ffi_payload_probe.exe
  $ payload () { printf '%s\n' "$2" > "$1.ml"; cp "$1.ml" "${1}_iface.mli"; melpy --target python --ppx melppx -c "$1.ml"; melpy --target python --ppx melppx -c "${1}_iface.mli"; "$PROBE" --compare "$1.cmi" "${1}_iface.cmi"; "$PROBE" "$1.cmi"; }
  $ payload plain_unit 'external f : unit -> unit = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[erased-unit] result=unit operation=call
  $ payload alias_unit 'type u = unit external f : u -> u = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[erased-unit] result=unit operation=call
  $ "$PROBE" --compare plain_unit.cmi alias_unit.cmi
  published FFI payloads match
  $ payload plain_string 'external f : string -> string = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=call
  $ payload shadow_unit 'type unit = string external f : unit -> unit = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=call
  $ "$PROBE" --compare plain_string.cmi shadow_unit.cmi
  published FFI payloads match
  $ payload label_unit 'type u = unit external f : x:u -> u = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[label:value] result=unit operation=call
  $ payload optional_unit 'type u = unit external f : ?x:u -> u = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[optional:value] result=unit operation=call
  $ payload callable 'type fn = int -> int external f : fn = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=call
  $ payload direct_call 'external f : int -> int = "f" [@@py.module "math"]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=call
  $ "$PROBE" --compare callable.cmi direct_call.cmi
  published FFI payloads match
  $ payload get_callable 'type fn = int -> int external f : int -> fn = "f" [@@py.get]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=get

Receiver-operation operand counts resolve aliases before CMI publication.
Each payload helper compares an implementation CMI with its interface CMI.

  $ payload direct_send 'external f : int -> int -> int = "f" [@@py.send]'
  published FFI payloads match
  arity=2 params=[value,value] result=identity operation=send
  $ payload alias_send 'type fn = int -> int -> int external f : fn = "f" [@@py.send]'
  published FFI payloads match
  arity=2 params=[value,value] result=identity operation=send
  $ "$PROBE" --compare direct_send.cmi alias_send.cmi
  published FFI payloads match
  $ payload direct_get 'external f : int -> int = "f" [@@py.get]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=get
  $ payload alias_get 'type fn = int -> int external f : fn = "f" [@@py.get]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=get
  $ "$PROBE" --compare direct_get.cmi alias_get.cmi
  published FFI payloads match
  $ payload direct_set 'external f : int -> int -> unit = "f" [@@py.set]'
  published FFI payloads match
  arity=2 params=[value,value] result=unit operation=set
  $ payload alias_set_tail 'type fn = int -> unit external f : int -> fn = "f" [@@py.set]'
  published FFI payloads match
  arity=2 params=[value,value] result=unit operation=set
  $ payload alias_set_whole 'type fn = int -> int -> unit external f : fn = "f" [@@py.set]'
  published FFI payloads match
  arity=2 params=[value,value] result=unit operation=set
  $ "$PROBE" --compare direct_set.cmi alias_set_tail.cmi
  published FFI payloads match
  $ "$PROBE" --compare direct_set.cmi alias_set_whole.cmi
  published FFI payloads match
  $ payload direct_melsend 'external f : int -> int -> int = "f" [@@mel.send]'
  published FFI payloads match
  arity=2 params=[value,value] result=identity operation=send
  $ payload alias_melsend 'type fn = int -> int -> int external f : fn = "f" [@@mel.send]'
  published FFI payloads match
  arity=2 params=[value,value] result=identity operation=send
  $ "$PROBE" --compare direct_melsend.cmi alias_melsend.cmi
  published FFI payloads match

A callable-valued getter has one receiver with either an explicit function
result or an alias, so both must publish the same one-operand specification.

  $ payload get_callable_explicit 'external f : int -> (int -> int) = "f" [@@py.get]'
  published FFI payloads match
  arity=1 params=[value] result=identity operation=get
  $ "$PROBE" --compare get_callable.cmi get_callable_explicit.cmi
  published FFI payloads match

Genuinely missing operands and invalid setter results still fail in both kinds.

  $ check_types 'external bad : int = "h" [@@py.send]'
  File "resolved.ml", line 1, characters 0-36:
  1 | external bad : int = "h" [@@py.send]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: expected a receiver argument
  File "resolved.mli", line 1, characters 0-36:
  1 | external bad : int = "h" [@@py.send]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: expected a receiver argument
  [2]
  $ check_types 'external bad : int = "h" [@@mel.send]'
  File "resolved.ml", line 1, characters 0-37:
  1 | external bad : int = "h" [@@mel.send]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: expected a receiver argument
  File "resolved.mli", line 1, characters 0-37:
  1 | external bad : int = "h" [@@mel.send]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.send: expected a receiver argument
  [2]
  $ check_types 'external bad : int = "h" [@@py.get]'
  File "resolved.ml", line 1, characters 0-35:
  1 | external bad : int = "h" [@@py.get]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.get: expected a receiver argument
  File "resolved.mli", line 1, characters 0-35:
  1 | external bad : int = "h" [@@py.get]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.get: expected a receiver argument
  [2]
  $ check_types 'external bad : int = "h" [@@py.set]'
  File "resolved.ml", line 1, characters 0-35:
  1 | external bad : int = "h" [@@py.set]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected a receiver argument
  File "resolved.mli", line 1, characters 0-35:
  1 | external bad : int = "h" [@@py.set]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected a receiver argument
  [2]
  $ check_types 'external bad : int -> unit = "h" [@@py.set]'
  File "resolved.ml", line 1, characters 0-43:
  1 | external bad : int -> unit = "h" [@@py.set]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  File "resolved.mli", line 1, characters 0-43:
  1 | external bad : int -> unit = "h" [@@py.set]
      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  [2]
  $ check_types 'type fn = int -> unit external bad : int -> int -> fn = "h" [@@py.set]'
  File "resolved.ml", line 1, characters 22-70:
  1 | type fn = int -> unit external bad : int -> int -> fn = "h" [@@py.set]
                            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  File "resolved.mli", line 1, characters 22-70:
  1 | type fn = int -> unit external bad : int -> int -> fn = "h" [@@py.set]
                            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  Error: py.set: expected receiver and value arguments with a unit result
  [2]
