<!-- SPDX-License-Identifier: MIT -->
# Unsupported Python module operations

Recursive modules (`module rec A : S = ... and B : T = ...`) are unsupported.
The Python target rejects recursive module declarations, including declarations
nested in module structures and unused declarations, with a located compile-time
error: `melange-python: unsupported construct recursive modules (module rec)`.

Recursive module initialization creates dummy module values and subsequently
updates them to tie recursive references. The pinned frontend lowers these
operations through `#init_mod` and `#update_mod` to grouped Lam `Pinit_mod` and
`Pupdate_mod`; Python does not implement that initialization/update protocol.
The backend also rejects those primitives explicitly. Ordinary recursive
functions, local modules, functors, and packing/unpacking first-class modules
use separate supported paths.

Dynamic module imports remain unsupported; see [compilation-unit imports](m3-unit-imports.md).

## Raw Python lexical limits

Both raw forms reject triple-quoted string tokens and strings spanning physical
lines, including formatted/template replacement fields and backslash-newline
continuations. Use ordinary escaped `\n` strings. Statement blocks reject tabs,
inconsistent indentation, incomplete suites and control flow escaping the
payload. Only structure items accept the statement form. Complete Python syntax
validation remains the responsibility of `python3 -m py_compile`; the compiler
checks lexical and structural containment without embedding a Python parser.

## JavaScript-only foreign operations

The Python target reports `not supported for --target python: <construct>`
with the source location. The complete contract is the
[ADR 0004 rejection inventory](adr/0004-python-ffi.md#limits-and-rejection-inventory).
This includes JS object/property syntax (`mel.obj`, `[%mel.obj]`, `##`, `#=`),
`typeof`, debugger, null/undefined values and conversions, constructors,
index operations, globals, JS raw code and JS function primitives. JS layout,
argument and result modifiers, `mel.config`, and unknown `mel.*` attributes
also fail closed. Only `mel.module` and `mel.send` are supported aliases;
use `py.get`, `py.set`, and `py.scope` for Python attributes and scopes.

Checks cover unused declarations, separate interfaces, imported primitives,
and JS-preprocessed ASTs before optimization. Serialized operations identify
`Ffi_obj_create` or `Pjs_call` when their original syntax is unavailable.
The authenticated temporary M2 Stdlib shim remains supported. Internal
non-nested option extraction synthesized by OCaml pattern compilation remains
an ordinary OCaml operation; a user-declared JS extraction primitive is rejected.
JavaScript target behavior is unchanged.

Runtime declaration identity, rather than the spelling `Js`, determines JS API
rejection: real `%identity` externals and aliased/opened JS types are rejected,
while a user-defined module named `Js` remains ordinary OCaml. `[@u]` and
preprocessed `Js.Fn` types are rejected at the user's source location. Included
signatures cannot publish JS primitives or JS-only types. Unknown `mel.*`
extensions also fail closed when no PPX runs or a later rewriter emits them.

Signature checks also inspect exception and extensible-variant constructor
arguments and GADT results, including imported declarations re-exported by
includes and module aliases. Runtime identity checks authenticate JS-specific
primitives and modules before trusting a persistent unit named `Js`; a separate
user `js.ml` remains ordinary OCaml. Missing Stdlib under `-nostdlib
-nopervasives` is a failed shim identity match. Python diagnostic location
fallbacks do not modify JavaScript ASTs or CMI data.

Signature validation includes constrained abstract-type parameters and complete
class/class-type declarations. In this pin, type privacy and the default
unboxed setting are flags; type-bearing fields are walked through Btype.
For Python implementations, target validation runs before inferred CMI/CMT
publication. A target rejection writes no new interface or annotation, does
not save a partial CMT, and preserves existing CMI/CMT bytes. `Py.Exn` remains
a supported Python API.

Type validation memoizes graph nodes and alias definitions without fully
unfolding recursive abbreviations. Recursive object and polymorphic-variant
types, including `-rectypes`, remain accepted; JavaScript-only payloads within
a cycle are still rejected with a source location.

## Tail-call limits

See [tail calls on Python](tail-calls.md) for guaranteed loop conversions,
ordinary-call limits, and an accumulator rewrite for frame exhaustion.
