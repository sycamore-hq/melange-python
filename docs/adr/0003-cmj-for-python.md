<!-- SPDX-License-Identifier: MIT -->

# ADR 0003: Python compilation-unit arity metadata

Status: Accepted

## Context

Python needs exported call arities for direct saturated cross-unit calls.
JavaScript metadata contains executable Lam bodies and a JavaScript program.
Sharing those files would permit target-specific declarations and optimization
bodies to leak between targets.

## Decision

Write `.melange-python-cmj/<uncapitalized-unit-name>.cmj` next to the emitted
Python file only when that file has the canonical importable basename
`<Unit>.py`, where `Unit` is the capitalized OCaml source unit name. Both default
output and explicit `-o out/B.py b.ml` publish `out/.melange-python-cmj/b.cmj`.
Renamed outputs such as `-o custom.py`, `-o out/custom.py`, or `-o -` do not
create or overwrite metadata: they do not replace the `B.py` artifact that
consumers import. Existing metadata remains bound to the canonical artifact.

Publish metadata after Python lowering, scope and tail-call passes, printing,
and output emission have succeeded. A failed lowering or output emission leaves
existing metadata unchanged, so a fresh consumer can still use the surviving
canonical Python program. The compiler creates the metadata subdirectory;
the output parent directory must exist. The compiler honors
`Clflags.dont_write_files`.

The file starts with `MelangePythonCMJ1` and a newline, followed by OCaml Marshal
of `{ exports : (string * Js_cmj_format.arity) array; pure : bool }`. Export
names are original OCaml names, sorted by name. Arity retains `Single` and
`Submodule`, including the complete `Lam_arity` stage list. This is an internal
format tied to the compiler/toolchain version, not a portable interchange format.
A format change requires a new magic/version and a rebuild of dependencies.

The serialized structure has no program, closed lambda, or call-summary body.
On load the shared optimizer receives arities, purity, empty program metadata,
`persistent_closed_lambda = None`, and `call_summary = Unknown`. Python also
skips collecting closed lambdas for export. Cross-module body inlining and
call-summary substitution are therefore disabled even with
`--mel-cross-module-opt`. Local optimizations remain available.

Lookup first checks the current Python output directory's metadata subdirectory.
It then uses the frontend's visible load path order (current/source directory
where included by the driver, followed by visible `-I`/library paths), appending
`.melange-python-cmj/<uncapitalized-unit-name>.cmj` to each directory. Use `-I .`
when compiling a consumer from the working directory and `-I path` for other
compiled dependencies. The first matching Python file wins; invalid version
headers produce an error. There is no fallback to an ordinary JS `.cmj`.
Missing Python metadata yields unknown arity and conservative effects; calls
use Curry as needed. Stdlib shim primitives can carry known lowering arities.

Only the first arity stage determines a direct Python call. A full two-argument
call to an arity `[2]` function emits `B.add(1, 2)`. Partial calls use Curry.
Arity `[1; 1]` must not become a two-argument Python call: the Curry adapter
applies the first argument and then calls the returned function. Module field
names use the existing signature-based Python export allocator, preserving
keyword/apostrophe/dunder handling and interface ordering.

## Consequences and validation

JS compilation continues to read/write its ordinary `.cmj` format. Python
compilation never creates or changes it. Dependencies require a Python build
for direct cross-unit calls; JS-only dependencies safely lack Python arities.
The Cram module-arity case checks direct calls, native OCaml output for partial
and staged applications, sanitized exports, `-I` lookup, missing metadata, and
byte-for-byte preservation of existing JS metadata with inlining enabled.
Failed and renamed rebuilds preserve the canonical artifact's metadata; fresh
consumers still execute against the surviving staged-arity program.
