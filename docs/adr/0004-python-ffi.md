<!-- SPDX-License-Identifier: MIT -->

# ADR 0004: Python foreign function interface

Status: Proposed for independent review in NAT-794.

## Context

The [technical decisions](https://linear.app/scull7/document/melange-python-technical-decisions-e9ac58202061)
require Python bindings through the shared external specification, positional
arguments, raw Python, and a public Python exception wrapper. This ADR is the
v0.1.0 implementation contract for M4, not a statement that the M3 compiler
already implements these operations. No compiler or runtime implementation is
changed by this ADR.

The pinned source uses the following paths and names:

- [ast_external_process.ml](../../compiler/ppx/ast_external_process.ml) validates
  externals, builds argument/return specifications, and selects external kinds.
  [ast_external.ml](../../compiler/ppx/ast_external.ml) rewrites declarations.
- [external_ffi_types.ml](../../compiler/jscomp/common/external_ffi_types.ml)
  defines `External_ffi_types.t`, `External_spec.t`, `params`, and
  `return_wrapper`. These types live in `common/`, not `core/`, and are exposed
  through `Melange_ffi`.
  [external_ffi_attributes.ml](../../compiler/jscomp/common/external_ffi_attributes.ml)
  currently recognizes non-internal `mel.*` attribute names; it does not yet
  recognize `py.*` or record target provenance.
- The PPX encodes the shared specification into `mel.internal.ffi`.
  [lam_convert.cppo.ml](../../compiler/jscomp/core/lam_convert.cppo.ml) reads
  `Primitive.description.prim_attrs`, deserializes it, and uses
  [lam_ffi.ml](../../compiler/jscomp/core/lam_ffi.ml) to construct `Pjs_call`
  and return wrappers. `Ffi_obj_create` instead produces `Pjs_object_create`.
- [ast_extensions.ml](../../compiler/ppx/ast_extensions.ml) and
  [melange_ppx.cppo.ml](../../compiler/ppx/melange_ppx.cppo.ml) currently parse
  `mel.raw` with the JavaScript parser and create `#raw_expr` / `#raw_stmt`.
  Python raw text must take a separate path.
- [js_implementation.cppo.ml](../../compiler/jscomp/core/js_implementation.cppo.ml)
  chooses the Python target; [lam_compile_python.ml](../../compiler/jscomp/core/lam_compile_python.ml)
  lowers grouped Lam; [py_dispatch_primitive.ml](../../compiler/jscomp/core/py_dispatch_primitive.ml)
  has an independent, closed Python primitive table.

## Decision

### Target separation and shared specifications

Reuse the shared `External_ffi_types` argument, result, module, scope, and
operation descriptions through `External_ffi_attributes`. The existing
`Js_call`, `Js_var`, `Js_send`, `Js_get`, and `Js_set` constructor names describe
reusable shapes; their names alone do not authorize a Python operation.
Add explicit target provenance to the encoded specification and preserve it
through `Primitive.description`, Lambda conversion, and grouped Lam. Preserve
source locations for both declarations and applications. Do not infer target
from the spelling of an external's Python name or from an erased `Pjs_call`.

Record whether an operation came from Python syntax or a permitted shared
alias. Keep this information for interfaces, separately compiled declarations,
partial applications, and raw nodes. Validate declarations before optimizations
can erase an unused operation. Validate again at the target dispatch boundary
so imported or synthesized primitives cannot bypass the check. Python metadata
must remain separate from JS metadata as in [ADR 0003](0003-cmj-for-python.md).

Target checks must start **before PPX expansion**, not only in Lambda or the
backend. In M4, `melc` must pass its resolved `--target` selection from
`Js_config.emit_target` to every Melange PPX invocation in the serialized PPX
context. Extend the existing context transport in
[cmd_ppx_apply.ml](../../compiler/jscomp/core/cmd_ppx_apply.ml); a subprocess
cannot read the driver's OCaml reference. Both implementation and interface
preprocessing, including `melc --as-ppx`, must receive the same target.
The PPX reads this context before any context-free extension handler or
external-attribute processor runs. A target-aware pre-expansion check rejects
wrong-target syntax before Flow parsing, JS attribute validation, or removal
diagnostics such as the one for `mel.send.pipe` can consume it. Handlers must
also check any syntax introduced by another rewriter before processing it.

For standalone preprocessing, add an explicit `--target python` / `--target js`
PPX option. Without an option or compiler context, retain the JS default and
its existing diagnostics; Python preprocessing must select Python explicitly.
If an explicit PPX option conflicts with compiler context, fail with a located
target-mismatch error rather than silently overriding either selection. Record
syntax provenance and locations in the preprocessed output independently of
the selected target. When a separately preprocessed AST or compiled interface
is later consumed by another target, validate its tagged external/raw nodes
again before lowering. Reject untagged legacy JS raw/FFI operations on Python;
never reinterpret them as Python. An error already produced by standalone JS
preprocessing cannot be replaced later: preprocessing must use the intended
target to obtain that target's early diagnostic.

The JS target rejects every Python-only `py.*` declaration and `[%py.raw]` /
`[%%py.raw]` with a source location. The Python target rejects JS-only syntax
with a source location and the diagnostic body:

```text
not supported for --target python: <construct>
```

For example, the body is `not supported for --target python: mel.obj` for an
object external and `not supported for --target python: Pjs_typeof` for that
primitive when only the primitive identity is available. Use source syntax as
`<construct>` when available. NAT-802 implements this diagnostic contract;
existing M2 diagnostics use older wording. Normal malformed Python declarations
also receive located validation errors (arity, payload, conflicting attributes).
Keep all existing JavaScript `mel.*` behavior and diagnostics on the JS target.

In particular, Python compilation of `[%mel.raw "1 if ready else 0"]` must
report `not supported for --target python: mel.raw` with the extension's source
location, even though its payload is invalid JavaScript. The same diagnostic
is required for `[%%mel.raw]`, with any payload, before the JS parser runs.
On JS, both `mel.raw` forms retain their current Flow parsing and diagnostics.
Both `py.raw` forms bypass Flow on **both** targets: Python handles their
Python payloads, while JS rejects their syntax without parsing the payload.

The Python alias allowlist is **exactly `mel.module` and `mel.send`**, for the
subset specified below. Apply Python validation to the complete specification,
including parameter and result modifiers; an allowed outer attribute does not
make a JS-only modifier valid. Mixing these aliases with supported `py.*`
attributes is allowed if their specifications agree. Duplicate contradictory
attributes fail. No other `mel.*` spelling is an implicit Python alias.

### Binding names, imports, and output notation

Examples below give exact Python operation fragments after lowering a saturated
call. Temporary names, exception guards, runtime imports, and export boilerplate
are omitted; the exception boundary below encloses each operation. `obj` denotes
a previously bound foreign object. Abstract OCaml types such as `widget` and
`path` describe foreign values without conversion to OCaml record dictionaries.
Values otherwise follow [ADR 0002](0002-value-representation.md).

A module payload must be one nonempty absolute dotted Python import path with
identifier components, such as `math`, `os.path`, or `urllib.parse`. Reject empty
paths, relative paths, filesystem paths, JS package paths, and tuple payloads
that request a JS binding hint. Import the complete dotted module, not just its
first component. Deduplicate by full path, sort paths lexicographically, and
allocate aliases `_mel_py_0`, `_mel_py_1`, ... in that order. Reserve these names
against source locals, exports, runtime names, and raw support bindings. This
is the Python import allocation contract; it does not change the JS allocator.

The external string names one Python attribute, not executable text. Use a
non-keyword Python identifier for each name and scope component. An empty
external string uses the OCaml declaration name if that name is a valid Python
identifier. It does **not** mean a module's default export or the module itself.
Bare `[@py.module]` (no payload) and whole-module/default-callable bindings are
unsupported in v0.1.0. `[@py.module ""]` is invalid. The `mel.module` alias
accepts only this same single-path, named-member subset, not
`Js_module_as_var`, `Js_module_as_fn`, or `Js_module_as_class` behavior.

### Supported attributes

#### `py.module`: functions, values, and classes

```ocaml
external sqrt : float -> float = "sqrt" [@@py.module "math"]
external pi : float = "pi" [@@py.module "math"]
let root = sqrt 9.
let circumference = pi
```

```python
import math as _mel_py_0
root = _mel_py_0.sqrt(9.0)
circumference = _mel_py_0.pi
```

A declaration with arrows is a callable binding (`Js_call` shape); one without
arrows is a value read (`Js_var` shape). Do not call a value or eagerly call a
function when taking its OCaml value. Class construction is an ordinary call:

```ocaml
type path
external make_path : string -> path = "Path" [@@py.module "pathlib"]
let p = make_path "notes"
```

```python
import pathlib as _mel_py_0
p = _mel_py_0.Path("notes")
```

Dotted modules work the same way. In one compilation unit containing both
bindings below, imports are deduplicated and sorted independently of declaration
order:

```ocaml
external quote : string -> string = "quote" [@@py.module "urllib.parse"]
external basename : string -> string = "basename" [@@py.module "os.path"]
let q = quote "a b"
let b = basename "/a/b"
```

```python
import os.path as _mel_py_0
import urllib.parse as _mel_py_1
q = _mel_py_1.quote("a b")
b = _mel_py_0.basename("/a/b")
```

`mel.module` can replace `py.module` in these examples on Python.

#### `py.send`: receiver first

```ocaml
type widget
external move : widget -> int -> int -> unit = "move" [@@py.send]
let () = move obj 10 20
```

```python
obj.move(10, 20)
```

The first OCaml argument is the receiver and is removed from the Python
argument list (`Js_send.self_idx = 0`, `new_ = false`, `variadic = false`). A
receiver-only external calls a zero-argument method. Never implement this as
receiver last merely because OCaml's `|>` operator passes its argument last.

In the pin, `mel_send_this_index` chooses the first nonconstant argument by
default and supports a `mel.this` type marker for another position. Python's
v0.1.0 subset has no constant-argument modifiers or receiver-position markers;
`mel.send` is an alias only for the receiver-first subset. Reject `mel.this`,
`py.this`, and removed `mel.send.pipe` forms on Python. Do not alter JS support
for `mel.this`. A send cannot also specify a module import. Scopes, if present,
are looked up on the receiver before the method name.

#### `py.get`: attribute read

```ocaml
external get_width : widget -> int = "width" [@@py.get]
let width = get_width obj
```

```python
width = obj.width
```

Require exactly one receiver argument, with `Js_get` shape. This is attribute
access, not dictionary indexing and not a method invocation. It cannot also
carry `py.module`.

#### `py.set`: attribute write

```ocaml
external set_width : widget -> int -> unit = "width" [@@py.set]
let result = set_width obj 30
```

```python
obj.width = 30
result = None
```

Require exactly receiver and value arguments and a `unit` result (`Js_set`
shape). Evaluate each once, perform the assignment, and produce Python `None`
when used as an expression. No module import is allowed. Get and set scopes
traverse attributes on the receiver before reading or writing the final member.

#### `py.scope`: nested lookup

```ocaml
external join : string -> string -> string = "join"
  [@@py.module "os"] [@@py.scope "path"]
let joined = join "a" "b"
```

```python
import os as _mel_py_0
joined = _mel_py_0.path.join("a", "b")
```

A string payload is one component; `[@@py.scope ("a", "b")]` is a nonempty
ordered list of components, not a dotted string to split. Lookup is module,
then scopes, then external member. Without a module or receiver, the first
scope resolves in the generated module's Python global/builtin namespace:

```ocaml
external read : string -> string = "read" [@@py.scope ("service", "cache")]
let data = read "key"
```

```python
data = service.cache.read("key")
```

The embedding application or a raw structure block must supply `service`.
A scope-only callable is explicit Python global lookup. A bare external with
no Python FFI attribute remains an OCaml/runtime primitive declaration and
must go through the closed primitive dispatcher; it is not an implicit global
Python call. Use `py.module "builtins"` for builtins, for example:

```ocaml
external length : string -> int = "len" [@@py.module "builtins"]
let n = length "abc"
```

```python
import builtins as _mel_py_0
n = _mel_py_0.len("abc")
```

### Arguments, unit, and application (v0.1.0)

Pass arguments by position in declaration order after receiver removal and
unit erasure. OCaml labels select OCaml parameters; they never become Python
keyword arguments. Do not reorder by source call-site label order. Unlabelled
`unit` call parameters are evaluated for effects and erased, following the
shared `Extern_unit` description: `unit -> t` invokes `f()`, and
`int -> unit -> t` invokes `f(i)`. A labelled unit is an actual positional
Python `None`. The receiver of send/get/set and the value of set are operands,
not erased call-unit placeholders. Reject a unit receiver.

```ocaml
external tick : unit -> unit = "tick" [@@py.module "clock_api"]
external send : x:int -> ?timeout:int -> unit -> unit = "send"
  [@@py.module "transport"]
let () = tick ()
let () = send ~x:7 ()
let () = send ~timeout:5 ~x:7 ()
```

```python
import clock_api as _mel_py_0
import transport as _mel_py_1
_mel_py_0.tick()
_mel_py_1.send(7, None)
_mel_py_1.send(7, 5)
```

For each optional parameter, test the OCaml option against
`caml_option.NONE`: absent maps to Python `None`; present maps to
`caml_option.val_from_option(value)`, removing exactly one `Some` level. Always
pass that position, including trailing absent options; never omit it or shift
later arguments. Thus Python default arguments are not selected by OCaml
absence. `Some ()` also passes Python `None`; `Some None` passes the OCaml
`NONE` sentinel as its payload, and another nested `Some` retains the proper
box depth. Do not call `val_from_option` on an absent option or leak a presence
box by passing it unchanged. A required parameter of an option type keeps the
ordinary OCaml option representation; this special rule is for optional labels.
Keyword-only parameters, omission semantics, automatic `*args`/`**kwargs`, and
automatic callback uncurrying are outside v0.1.0. Use an explicit adapter.

For a result typed `unit`, evaluate the foreign operation exactly once and
replace any Python return value by `None` (`Return_replaced_with_unit`). This
also applies when the foreign function returns a non-None object. Other results
are not subject to JS null/undefined wrappers.

Keep OCaml currying and higher-order use. The pinned frontend's
`Translprim.transl_primitive` in
[translprim.ml](../../compiler/vendor/melange-compiler-libs/lambda/translprim.ml)
eta-expands a primitive taken as a value into a curried function with
`prim_arity` parameters. A partial application captures arguments without
performing the foreign operation; call Python once when the OCaml external's
arity is saturated. A `unit` parameter counts toward that OCaml arity even
though it is erased at the boundary. Higher-order wrappers retain target
provenance, argument conversion, and exception handling. Over-application
applies the returned OCaml function normally; do not add extra Python arguments.
Use existing Curry adaptation for partial/staged applications as in ADR 0003.

### Raw Python expressions and statement blocks

Both forms require exactly one literal OCaml string. Accept quoted or raw
OCaml strings, decode their delimiters normally, and retain the payload source
location. Do not interpret the payload with Flow or any JavaScript parser.
Add target-tagged raw expression and raw statement representations; do not
reuse an untagged `#raw_expr` / `Praw_js_code` path that loses provenance.
The JS target rejects these nodes even when received from a compiled interface.
The early PPX target check specified above must run before either raw handler;
backend rejection alone cannot protect a payload from the JS parser.

```ocaml
let answer : int = [%py.raw "40 + 2"]
```

```python
answer = (40 + 2)
```

Emit expression text enclosed in parentheses. Permit a multiline expression
only within this parenthesized expression context; the payload must describe
one expression, never an assignment, suite, or statement sequence. Reject empty
payloads, incompatible delimiters, indentation that escapes the generated
context, and statement-form placement in an expression slot. A multiline
`x = 1\ny = 2` is not an expression and must not become verbatim output.
Raw expressions can occur wherever a value expression is permitted. The user
is responsible for the OCaml type assertion and for using actual Python names;
raw text does not participate in OCaml identifier renaming.

```ocaml
[%%py.raw {|
  def twice(x):
      return x * 2
|}]
let result : int = [%py.raw "twice(21)"]
```

```python
def twice(x):
    return x * 2
result = (twice(21))
```

For v0.1.0, reject **all triple-quoted Python string literal tokens** in both
raw forms, including single-line triple-quoted strings, docstrings, and
prefixed triple-quoted strings (`r`, `b`, `f`, and valid prefix combinations).
This deliberately chooses fail-closed rejection instead of token-aware
relocation of multiline string contents. Before trimming, dedenting, adding
parentheses, or indenting, scan the decoded payload with Python lexical rules
and issue a located compile diagnostic:

```text
py.raw: triple-quoted string literals are not supported in v0.1.0
```

Recognize tokens rather than searching for quote substrings: triple quotes in
comments or inside an ordinary quoted string are data, not a triple-quoted
token. Additionally, reject **any string, formatted-string, or template-string
literal that spans physical lines**, in both `[%py.raw]` and `[%%py.raw]`,
before any whitespace normalization. This includes backslash-newline string
continuations and Python 3.12 PEP 701 f-strings whose replacement fields span
physical lines, even with single-quote delimiters. Apply the same rule to
Python 3.14 t-strings/template strings if encountered. Track the complete
literal from opening prefix/delimiter to closing delimiter, including nested
replacement fields; checking only literal-text tokens misses this case.
Use the located diagnostic:

```text
py.raw: string literals spanning physical lines are not supported in v0.1.0
```

Single-line ordinary strings and f-strings remain supported (except the
triple-quoted forms rejected above); do not reject a single-line f-string merely
because it has a replacement field. Users can represent newlines with `\n`
escapes in ordinary single-line string tokens or concatenate such tokens in a
parenthesized expression. The compiler must never silently alter bytes or
characters inside string literals in either raw form. Expression wrapping and
block indentation may change only whitespace outside supported string tokens.

`[%%py.raw]` is a structure item, never a value. After this lexical validation,
remove blank edge lines, dedent the common leading whitespace of nonblank
lines, preserve relative suite indentation, and add the generated statement block's indentation to
every nonblank line. Reject inconsistent indentation and tab-based indentation;
never allow dedenting out of the generated block. At top level it defines
module globals; in an OCaml local module structure it emits statements at that
structure's execution point using that generated scope. It does not introduce
an extra Python function scope. It is not permitted in a signature, pattern,
type, or expression slot. A complete suite such as a `def` or `if` must stay in
one payload; a trailing colon cannot capture following generated statements.
Reject context-escaping `return`, `yield`, `break`, `continue`, `global`, and
`nonlocal` at the payload's outer level; valid control flow inside a complete
nested function/loop remains Python's responsibility.

The compiler checks literal payload, placement, Python string-token boundaries,
balanced expression delimiters, and indentation/context containment. It need
not embed a full Python parser.
Tests run `python3 -m py_compile` on generated modules for complete Python syntax
validation, including multiline and nested-suite cases. Invalid syntax must
never be checked by the JS parser. Raw text is an explicit escape hatch, not
an automatically wrapped foreign call: use supported bindings or an explicit
adapter when exception conversion is required.

### Python exception boundary: `Py.Exn`

The OCaml `py` library exposes the following public interface:

```ocaml
module Exn : sig
  type t
  exception Error of t
  val name : t -> string
  val message : t -> string
end
```

It is available as `Py.Exn.Error`, `Py.Exn.name`, and `Py.Exn.message`. The opaque
payload retains the original Python exception. `name` gives its class name
(e.g. `ValueError`); `message` gives `str(error)` in the canonical string
representation from ADR 0002. Message formatting must not mask the exception
if `__str__` fails; retain the runtime's safe fallback.

At each supported foreign operation boundary (call, constructor call, method,
attribute lookup, or assignment), preserve OCaml `CamlError` unchanged, then
catch Python `Exception` and raise `CamlError` with a `Py.Exn.Error` OCaml
exception value containing the original Python error. Include callable/member
resolution in this guard. Evaluate OCaml argument expressions outside it, so
ordinary OCaml evaluation is not reclassified as a foreign error.

Do not catch `BaseException`: `KeyboardInterrupt`, `SystemExit`, and other
process-control exceptions propagate unchanged. `CamlError` derives from
`Exception`, so it must be handled before the generic `Exception` case. An
OCaml callback raising `CamlError` across Python must preserve its original
constructor and payload. Foreign `RecursionError` at an FFI boundary is a
`Py.Exn.Error`; normal OCaml recursion exhaustion retains `Stack_overflow`.

Allocate one canonical generative extension ID for `Py.Exn.Error` and share it
between the runtime and compiled `Py` library. Do not generate separate IDs
when each side imports or declares the constructor. Pattern matching must work
across compilation units, callbacks, and repeated imports. Replace the interim
`FOREIGN_EXN_ID = create("Melange_python.Error")` mechanism in
[caml_exceptions.py](../../runtime/python/melange_runtime/caml_exceptions.py)
from NAT-777; that interim name is not the public M4 exception contract.

The NAT-778 entry-point handler reports an uncaught `Py.Exn.Error` on stderr
with its Python name and message, flushes output, and exits with status 2,
without a Python traceback. Module imports propagate `CamlError` to the caller;
process-control exceptions remain unconverted. Preserve the reporting and
encoding rules in [semantics.md](../semantics.md#uncaught-exceptions).

### Limits and rejection inventory

Python classes are called directly; `py.new` is unnecessary and rejected. Use
`py.module` / `py.scope` callable bindings, as in `pathlib.Path` above. `py.as`
is deferred, including parameter constants and layout overrides. `py.variadic`
and `mel.variadic` are deferred; an array argument stays one positional list
argument and is never spread. `mel.obj` and `[%mel.obj]` construct JS objects,
not Python records or dictionaries, and are rejected.

The following inventory is a rejection contract for NAT-802, in addition to
ordinary unsupported OCaml language features documented elsewhere. All receive
the located `not supported for --target python: <construct>` diagnostic:

| Source operation / shared representation | Reason / Python alternative |
| --- | --- |
| `mel.obj`, `[%mel.obj]`, `Ffi_obj_create`, `Pjs_object_create` | JS object construction; use an OCaml record or explicit Python adapter |
| `##`, `#=`, `Pjs_unsafe_downgrade` | Unsafe JS property operations; use `py.get` / `py.set` / `py.send` |
| `typeof`, `Pjs_typeof` | JS type query |
| `mel.debugger`, `Pdebugger` | JS debugger statement |
| `Js.null`, `Js.undefined`, `Js.nullable`, `mel.null`, `mel.undefined`, `mel.nullable` | JS null/undefined values and conversions, not OCaml unit or options |
| `mel.return` (including `{nullable}`, `null_to_opt`, `undefined_to_opt`), `Pnull_to_opt`, `Pundefined_to_opt`, `Pnull_undefined_to_opt` | JS return conversions; use the specified Python optional boundary |
| `mel.new`, `Js_new`, `Js_module_as_class` | JS constructor semantics; Python calls classes normally |
| `mel.get_index`, `mel.set_index`, `Js_get_index`, `Js_set_index` | JS indexing specifications; use a Python callable adapter |
| `mel.val`, `mel.external`, JS global bindings such as `window` | JS global resolution; explicit Python scope/module bindings are required |
| `mel.get`, `mel.set`, `mel.scope` | Not accepted aliases; use the corresponding `py.*` attributes |
| `mel.as`, `mel.tag` | JS parameter constants and variant layout overrides; M2 already rejects the layout overrides |
| `mel.variadic`, `mel.spread`, `mel.uncurry`, `mel.this`, `mel.send.pipe` | JS argument/callback/receiver modifiers outside the shared subset |
| `mel.raw`, `[%mel.raw]`, `[%%mel.raw]`, `Praw_js_code` | JS raw text; use target-tagged Python raw forms |
| `mel.re`, `mel.node`, `mel.meth`, `mel.open`, `mel.time` | JS extensions and object/function conventions |
| `mel.string`, `mel.int`, `mel.unwrap`, `mel.ignore`, `mel.optional`, `mel.inline` | No Python FFI argument/result/layout modifier alias in v0.1.0 |
| `Js.*` primitives, including JS apply/function-making operations | JS runtime APIs are outside the release scope |

`mel.config` is not an FFI alias and cannot select JS-only behavior in Python.
Compiler-generated `mel.internal.*` annotations are implementation transport,
not user authorization to bypass provenance checks. Any other `mel.*` FFI
attribute, including unknown future attributes, fails closed; do not silently
ignore it on Python. Unknown/deferred `py.*` attributes also fail with a source
error. This rule makes the allowlist complete without assigning invented
semantics to attributes the pin does not recognize.

Keep the temporary [M2 Stdlib shim](../m2-stdlib-shim.md) until NAT-812 in M5.
[py_js_ffi_shim.ml](../../compiler/jscomp/core/py_js_ffi_shim.ml) recognizes the
interim console-log and `Number.NaN` specifications, and preserves the typed
`Stdlib.string_of_int` origin separately. These compatibility paths are not
public `Js.*` support or additional `mel.*` aliases. Preserve supported Stdlib
behavior while enforcing target separation for user declarations; do not
broaden the shim based on an erased specification shared with `Js.*`.

## Consequences and validation

M4 implementation must preserve target provenance before frontend erasure,
keep JS parsing separate, and add Python lowering without changing JS output.
The remaining M4 issues implement attributes, raw nodes, positional arguments,
`Py.Exn`, diagnostics, and integration coverage. Documentation-only acceptance
of this ADR does not establish that those implementation tests already pass.

For each supported attribute, test declaration and generated Python behavior,
as a direct call/value and through a separately compiled interface. Include
module values, dotted imports, deduplication, sorted collision-safe aliases,
scopes on globals/modules/receivers, constructor calls, unit erasure and unit
results, receiver-first alias calls, partial and higher-order applications.
Check all optional cases above, including a missing middle position and nested
options. Compare labelled call-site reordering with declaration order.

Test raw expression precedence, quoted/raw delimiters, multiline expressions,
structure blocks at module and local-structure execution points, indentation,
and invalid placements. Compile complete outputs with `python3 -m py_compile`.
NAT-797 must include a raw structure block at a nested execution point with a
triple-quoted payload whose intended value is `a` followed by newline and `b`.
Assert the located triple-quoted-string rejection above, rather than accepting
an output whose enclosing indentation changes that value. Test the same token
at top level and in `[%py.raw]`, prefixed and single-line triple-quoted tokens,
and backslash-newline string continuations. Positive cases must preserve the
exact `a\nb` value using an ordinary escaped string in both raw forms, including
a nested block; also accept quote-like text inside ordinary strings/comments.
NAT-797 must also put `result = f"{(\n    42\n)=}"` (with actual physical
newlines in place of the displayed `\n` escapes) in a nested raw statement
block and assert the located physical-line rejection above. Test the equivalent
literal in raw expression form, multiline template-string replacement fields
on Python 3.14, and positive single-line ordinary-string/f-string literals.
The debug `=` field must never acquire different whitespace in its value as
a result of generated indentation.
Test exception name/message, canonical constructor matching across units,
callback `CamlError` preservation, foreign `RecursionError`, process-control
propagation, and the exit-2 stderr entry-point behavior.

For every rejection row, assert a source location and the diagnostic body;
include unused declarations, parameter/result modifiers on otherwise accepted
aliases, and separate interfaces. Compile Python-only inputs under JS and
JS-only inputs under Python, including both raw forms. Add regressions for
invalid-JS `mel.raw` payloads on Python (expression and structure),
early `mel.send.pipe` rejection, and Python raw rejection on JS without Flow.
Exercise standalone PPX target selection and conflicting context, and consume
tagged separately preprocessed inputs under the opposite target. Run pinned
upstream JS checks to establish that accepted JS `mel.*` behavior remains unchanged. Keep
[unsupported.md](../unsupported.md), semantics, and [modules.md](../modules.md)
aligned as implementation lands. For this documentation change, verify relative
links and symbol paths, MIT SPDX, `git diff --check`, and `make check-no-js`.
