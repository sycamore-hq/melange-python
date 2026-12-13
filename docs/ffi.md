<!-- SPDX-License-Identifier: MIT -->

# Python foreign function interface

Use the recommended `py.*` spellings for Python bindings. Values follow
[the value representation](adr/0002-value-representation.md); abstract OCaml
types can describe foreign objects. Class construction is a normal callable
binding, for example `Path` from `pathlib` with `py.module`.

| Attribute or form | Python behavior and limits |
| --- | --- |
| `py.module "math"` | Import a full absolute dotted module path and bind the named function or value. Arrows declare a callable; no arrows declare a value read. Empty strings use the OCaml declaration name. Bare module attributes, empty module paths, default exports and whole-module bindings are unsupported. |
| `py.send` | Call the named method on the first argument; remove that receiver from the positional call arguments. A receiver-only declaration calls a zero-argument method. No module import is allowed. |
| `py.get` | Read an attribute from exactly one receiver. This is attribute access, not dictionary indexing. No module import is allowed. |
| `py.set` | Assign an attribute with exactly receiver and value arguments and a `unit` result. Evaluate each operand once and return Python `None`. No module import is allowed. |
| `py.scope "path"` or `py.scope ("a", "b")` | Traverse ordered attribute components before the named member, on a module or receiver. Without either, resolve the first component in the generated Python globals/builtins. A dotted string is not split into components. |
| `[%py.raw "expression"]` | Insert one Python expression in parentheses, with an OCaml type assertion supplied by the author. |
| `[%%py.raw {| statements |}]` | Insert a Python statement block at its structure execution point; top-level definitions can supply globals for `py.scope`. |
| `mel.module`, `mel.send` | Allowed shared aliases for the same named-member module and receiver-first method subsets. Prefer `py.module` and `py.send`. No other `mel.*` attribute is a Python alias. |

Module paths must have nonempty identifier components. Member and scope names
must be non-keyword Python identifiers. Imports are deduplicated, sorted by
full path, and assigned reserved `_mel_py_0`, `_mel_py_1`, … aliases.
Non-ASCII identifiers use exact string lookup to avoid Python normalization.
A bare external without a Python attribute is a runtime primitive declaration,
not an implicit Python global call.

## Arguments and results

Calls pass arguments by position in declaration order, after removing a method
receiver and unlabelled unit call parameters. OCaml labels never become Python
keyword arguments. For example, `x:int -> ?timeout:int -> unit -> unit` passes
`(x, None)` when timeout is absent and `(x, timeout)` when present. It always
passes that optional position, so absence does not select a Python default.
Present options unwrap exactly one `Some` layer. Required option values retain
the normal OCaml representation.

`unit -> t` calls `f()`; `int -> unit -> t` calls `f(i)`. Unit arguments are still
evaluated for effects. Labelled unit arguments pass Python `None`; get/set
operands are not erased. A unit receiver is rejected. A result typed `unit`
discards any foreign return value and yields Python `None`. Partial application
captures arguments and performs the foreign operation only when the OCaml arity
is saturated. Keyword-only arguments, variadic calls, omission semantics,
`py.as`, and automatic callback uncurrying need explicit adapters or are deferred.

## Raw Python and exceptions

Both raw forms require one literal OCaml string and bypass the JavaScript
parser. Raw text uses actual Python names rather than renamed OCaml bindings.
The compiler checks placement and indentation; tests check generated Python
syntax. Multiline expressions must remain a single parenthesized expression.
Triple-quoted Python string tokens and any string literal spanning physical
lines are rejected, including multiline f-string replacement fields. Ordinary
single-line strings and f-strings are supported. Raw operations do not receive
the automatic foreign exception guard; use an attributed external to call a
raw-defined helper when that boundary is needed.

The public [Py library](../lib/py/py.mli) provides `Py.Exn.Error` with an opaque
payload and `Py.Exn.name` / `Py.Exn.message`. Supported foreign calls, method
calls, lookups and assignments catch Python `Exception` and wrap it as this
OCaml exception. The payload retains the original Python exception; the helpers
return its class name and message (with a safe fallback if formatting fails).
Existing OCaml `CamlError` exceptions preserve their identity, including across
callbacks. OCaml argument evaluation remains outside the foreign guard.
`BaseException` subclasses outside `Exception`, including `KeyboardInterrupt`
and `SystemExit`, propagate unchanged. Foreign `RecursionError` is wrapped;
normal OCaml recursion exhaustion remains `Stack_overflow`.

An uncaught `Py.Exn.Error` at the entry point prints its Python name and message
to stderr, flushes output, and exits with status 2 without a Python traceback.
Importing a generated module propagates the OCaml exception to its caller.
See [exception semantics](semantics.md#uncaught-exceptions).

JavaScript-only constructs (including `mel.raw`, `mel.obj`, `mel.new`, `mel.this`,
`mel.send.pipe`, JS null/undefined modifiers and `Js.*` APIs) are rejected on
the Python target. Python-only syntax is rejected on JavaScript. See the
[unsupported inventory](unsupported.md) and the full
[FFI contract](adr/0004-python-ffi.md) for validation and diagnostic rules.

## Build and run the checked examples

From the repository root with the project opam switch active:

```sh
python3 scripts/gen_py_rules.py tests/ffi/sqrt --ppx melppx --check
python3 scripts/gen_py_rules.py tests/ffi/raw --ppx melppx --check
python3 scripts/gen_py_rules.py tests/ffi/value_error --ppx melppx --py-library --check
dune build @tests/ffi/py
dune runtest tests/ffi
(cd _build/default/tests/ffi/sqrt/dist && env -u PYTHONPATH python3 -m Main)
(cd _build/default/tests/ffi/raw/dist && env -u PYTHONPATH python3 -m Main)
(cd _build/default/tests/ffi/value_error/dist && env -u PYTHONPATH python3 -m Main)
make test
```

Omit `--check` to regenerate a committed `dune.inc`. Each package includes its
generated rules and publishes `Main.py`, metadata, `__init__.py` and
`melange_runtime` into `dist/`. The `--ppx melppx` option enables Python FFI
preprocessing; `--py-library` also publishes the compiled `Py` library and its
metadata for exception matching. See [module builds](modules.md).
The Dune `runtest` rules compile the generated Python, execute with `PYTHONPATH`
unset, and compare exact stdout. `make test` also checks generated rules,
these verbatim source/output blocks, links, license header, and the absence of
`mel.*` attributes in all three source examples.

## Module function and value

[sqrt/main.ml](../tests/ffi/sqrt/main.ml)

<!-- example: sqrt/main.ml -->
```ocaml
(* SPDX-License-Identifier: MIT *)
external sqrt : float -> float = "sqrt" [@@py.module "math"]
external pi : float = "pi" [@@py.module "math"]
let () =
  print_float (sqrt 81.); print_newline ();
  print_endline (if pi > 3. && pi < 4. then "pi is between 3 and 4" else "unexpected pi")
```

[sqrt/expected.stdout](../tests/ffi/sqrt/expected.stdout)

<!-- example: sqrt/expected.stdout -->
```text
9.
pi is between 3 and 4
```


## Raw block and expression

[raw/main.ml](../tests/ffi/raw/main.ml)

<!-- example: raw/main.ml -->
```ocaml
(* SPDX-License-Identifier: MIT *)
[%%py.raw {|
  class Helpers:
      @staticmethod
      def twice(x):
          return x * 2
|}]
external twice : int -> int = "twice" [@@py.scope "Helpers"]
let offset : int = [%py.raw "1 + 1"]
let () = print_int (twice 20 + offset); print_newline ()
```

[raw/expected.stdout](../tests/ffi/raw/expected.stdout)

<!-- example: raw/expected.stdout -->
```text
42
```


## Catch ValueError

[value_error/main.ml](../tests/ffi/value_error/main.ml)

<!-- example: value_error/main.ml -->
```ocaml
(* SPDX-License-Identifier: MIT *)
external parse_int : string -> int = "int" [@@py.module "builtins"]
let () =
  try ignore (parse_int "x") with
  | Py.Exn.Error e ->
      print_endline (Py.Exn.name e);
      print_endline (Py.Exn.message e)
```

[value_error/expected.stdout](../tests/ffi/value_error/expected.stdout)

<!-- example: value_error/expected.stdout -->
```text
ValueError
invalid literal for int() with base 10: 'x'
```
