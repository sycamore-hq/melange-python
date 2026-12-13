Python FFI declarations and target provenance (SPDX-License-Identifier: MIT).

  $ unset PYTHONPATH
  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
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
  Error: PPX target mismatch: explicit --target conflicts with compiler context
  $ melpy --target python --ppx 'melc --as-ppx' -c bindings.ml

Malformed arguments retain Python attribute names in located errors.

  $ reject () { printf '%s\n' "$1" > bad.ml; melpy --target python --ppx melppx -c bad.ml > error 2>&1; grep 'line 1, characters' error | sed 's/.*line 1.*/located/' | head -1; tail -1 error; }
  $ reject 'external f : int -> int = "f" [@@py.module ""]'
  located
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module]'
  located
  Error: py.module: expected a single string
  $ reject 'external f : int -> int = "f" [@@py.module ("math", "hint")]'
  located
  Error: py.module: expected a single string
  $ reject 'external f : int -> int = "f" [@@py.module ".math"]'
  located
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "foo/bar"]'
  located
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "@pkg/name"]'
  located
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "a..b"]'
  located
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "f" [@@py.module "class"]'
  located
  Error: py.module: expected a nonempty absolute dotted Python module path
  $ reject 'external f : int -> int = "class" [@@py.module "math"]'
  located
  Error: py.module: expected a Python identifier member name
  $ reject 'external f : int -> int = "f" [@@py.scope "a.b"]'
  located
  Error: py.scope: expected Python identifier components
  $ reject 'external f : int -> int = "f" [@@py.scope ()]'
  located
  Error: py.scope: expected a single string
  $ reject 'external f : int -> int = "f" [@@py.scope ("a", 1)]'
  located
  Error: py.scope: expected Python identifier strings
  $ reject 'external f : int -> int = "f" [@@py.module "math"] [@@mel.module "math"]'
  located
  Error: py.module: duplicate attribute
  $ reject 'external f : int -> int = "f" [@@py.send] [@@mel.send]'
  located
  Error: py.send: duplicate attribute
  $ reject 'external f : unit -> int = "f" [@@py.send]'
  located
  Error: py.send: unit receiver is not supported
  $ reject 'external f : unit -> int = "f" [@@mel.send]'
  located
  Error: py.send: unit receiver is not supported
  $ reject 'external f : int -> int = "f" [@@py.send] [@@py.module "math"]'
  located
  Error: py.send: cannot be combined with py.module
  $ reject 'external f : int -> int = "f" [@@py.get] [@@py.module "math"]'
  located
  Error: py.get: cannot be combined with py.module
  $ reject 'external f : unit -> int = "f" [@@py.get]'
  located
  Error: py.get: unit receiver is not supported
  $ reject 'external f : int -> int -> int = "f" [@@py.get]'
  located
  Error: py.get: expected exactly one receiver argument
  $ reject 'external f : int -> int -> int = "f" [@@py.set]'
  located
  Error: py.set: expected receiver and value arguments with a unit result
  $ reject 'external f : int -> unit = "f" [@@py.set]'
  located
  Error: py.set: expected receiver and value arguments with a unit result
  $ reject 'external f : unit -> int -> unit = "f" [@@py.set]'
  located
  Error: py.set: unit receiver is not supported
  $ reject 'external f : int -> int = "f" [@@py.send "x"]'
  located
  Error: py.send: does not expect a payload
  $ reject 'external f : int -> int = "f" [@@py.get] [@@py.send]'
  located
  Error: py.send: conflicting receiver operations
  $ reject 'external f : int -> int = "f" [@@py.new]'
  located
  Error: not supported for --target python: py.new
  $ reject 'external f : int -> int = "f" [@@py.as]'
  located
  Error: not supported for --target python: py.as
  $ reject 'external f : int -> int = "f" [@@py.variadic]'
  located
  Error: not supported for --target python: py.variadic
  $ reject 'external f : int -> int = "f" [@@py.this]'
  located
  Error: not supported for --target python: py.this
  $ reject 'external f : int -> int = "f" [@@py.future]'
  located
  Error: not supported for --target python: py.future
  $ reject 'external f : int -> int = "f" [@@mel.send.pipe]'
  located
  Error: not supported for --target python: mel.send.pipe
  $ reject 'external f : int -> int = "f" [@@mel.this]'
  located
  Error: not supported for --target python: mel.this
  $ reject 'external f : int -> int = "f" [@@mel.get]'
  located
  Error: not supported for --target python: mel.get
  $ reject 'external f : int -> int = "f" [@@mel.set]'
  located
  Error: not supported for --target python: mel.set
  $ reject 'external f : int -> int = "f" [@@mel.scope]'
  located
  Error: not supported for --target python: mel.scope
  $ reject 'external f : int -> int = "f" [@@mel.variadic]'
  located
  Error: not supported for --target python: mel.variadic
  $ reject 'external f : (int [@mel.this]) -> int = "f" [@@mel.send]'
  located
  Error: not supported for --target python: mel.this
  $ reject 'external f : (int [@py.this]) -> int = "f" [@@py.send]'
  located
  Error: not supported for --target python: py.this
  $ reject 'external f : int -> (int [@mel.return nullable]) = "f" [@@mel.module "math"]'
  located
  Error: not supported for --target python: mel.return

JS rejects Python attributes before malformed argument checks.

  $ printf '%s\n' 'external f : int -> int = "f" [@@py.module ""]' > wrong.ml
  $ melpy --target js --ppx melppx -c wrong.ml 2>&1 | tail -1
  Error: not supported for --target js: py.module

Python preprocessing rejects JS syntax before the JS parser/removal diagnostic.

  $ reject 'let x : int = [%mel.raw "1 if True else 0"]'
  located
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
  Error: not supported for --target python: JavaScript FFI
