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
create or overwrite metadata for the source unit. A renamed output can replace
another unit's canonical file (for example, `other.ml -o B.py`); the digest
check below then rejects that unit's old metadata.

Complete Python lowering, scope and tail-call passes, and rendering before
publication. For canonical output, create unique temporary files in the
metadata and Python output directories. Write metadata first, then the rendered
Python bytes. Only after both writes succeed, atomically rename the Python
temporary file over `<Unit>.py`, then the metadata temporary file over its
`.cmj`. Clean temporary files on both success and failure. An unwritable
metadata directory therefore fails before replacing the surviving Python file;
a read-only `.cmj` can be replaced by rename in a writable directory. The two
renames are not one transaction: digest validation makes a surviving mismatched
pair safe if the process stops or metadata rename fails between them.
The compiler creates the metadata subdirectory; the output parent directory
must exist. The compiler honors `Clflags.dont_write_files`.

The file starts with `MelangePythonCMJ2` and a newline, followed by OCaml Marshal
of `{ exports : (string * Js_cmj_format.arity) array; pure : bool;
py_digest : Digest.t }`. `py_digest` is `Digest.string` of the exact rendered
Python bytes (equivalent to `Digest.file` of the emitted file). Export names
are original OCaml names, sorted by name. Arity retains `Single` and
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
For a candidate `<dir>/.melange-python-cmj/<unit>.cmj`, verify that
`<dir>/<Unit>.py` exists and its `Digest.file` equals `py_digest`. Missing,
unreadable or changed Python output invalidates all metadata from that file,
including purity. This yields unknown arity and conservative effects; calls
use Curry as needed, without searching for a later candidate. The same fallback
handles missing Python metadata. Stdlib shim primitives can carry known lowering arities.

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

Digest regressions cover another unit overwriting `B.py`, manual edits, and
missing Python output. Permission regressions check atomic replacement of a
read-only metadata file and preservation of the previous pair when the metadata
directory is unwritable. Fresh consumers still execute safely in each case.
