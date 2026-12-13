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
