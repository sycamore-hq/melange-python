<!-- SPDX-License-Identifier: MIT -->

# Melange Python semantics

Melange Python follows the integer widths of Melange's JavaScript target.
These differ from native 64-bit OCaml, whose `int` has 63 bits and whose
`nativeint` has 64 bits.

## Integers

`int`, `int32`, and `nativeint` are Python `int` values constrained to signed
32-bit two's-complement integers: `[-2^31, 2^31 - 1]`. Arithmetic wraps modulo
`2^32`, including addition, subtraction, negation, and multiplication.
For example, `2147483647 + 1` is `-2147483648`, and negating `-2147483648`
returns `-2147483648`. Runtime operations accept Python integers and normalize
the operands and results to this range.

Integer division truncates toward zero, as in OCaml. The remainder has the
sign of the dividend, unless it is zero. Thus `-7 / 2` is `-3`, and
`-7 mod 2` is `-1`. Python's floor division (`//`) and modulo (`%`) do not
provide these rules for negative operands. The overflow case `min_int / -1`
wraps to `min_int`, and `min_int mod -1` is `0`.

All shift counts are masked modulo 32 (`n & 31`), including negative counts.
`lsl` wraps its result to 32 bits. `asr` preserves the sign bit. `lsr` shifts
zero bits into the unsigned 32-bit representation and wraps the result back
to signed 32-bit: `-1 lsr 1` is `2147483647`, while `-1 lsr 0` is `-1`.
Bitwise and, or, xor, and complement also return signed 32-bit values.

`melange_runtime.caml_int32` provides these operations, `to_int32`, and the
constants `MIN_INT` and `MAX_INT`. Division and remainder by a divisor that
normalizes to zero raise `CamlError` carrying the shared OCaml exception value
`melange_runtime.caml_exceptions.Division_by_zero`.

`int64` will use signed 64-bit wraparound, with range `[-2^63, 2^63 - 1]`.
Its implementation is planned for M5.

### Disabling integer division checks

The Python target honors `-mel-no-check-div-by-zero`, as the JavaScript target
does. Nonzero integer division and remainder still truncate toward zero and
use signed 32-bit results. With checks disabled, a zero divisor produces `0`
for division and float NaN for remainder, matching upstream JavaScript coercion
and remainder. The default checked helpers raise `CamlError` carrying
`caml_exceptions.Division_by_zero`. See
[`INT_WIDTH_DIFFS.md`](../tests/golden/INT_WIDTH_DIFFS.md) for regression cases.

## Floats and byte strings

Float division returns IEEE-754 signed infinities or NaN for zero divisors.
Float comparisons use IEEE predicates, whereas total float comparison orders
NaN before all other floats and compares two NaNs as equal. Float-to-int
conversion truncates toward zero and wraps to signed 32 bits. Nonfinite
float-to-int inputs produce zero, matching Melange's ToInt32 convention;
native OCaml leaves out-of-range conversions unspecified.

Strings use canonical UTF-8 with `surrogateescape`. Length, indexing,
concatenation, and comparison operate on encoded bytes. Checked string and
byte indexing reject negative offsets and raise `Invalid_argument("index out
of bounds")`. String/byte conversions copy; byte mutations never alter the
original string. Numeric formatting currently supports a single C-style
numeric conversion; complete Printf formatting belongs to the library milestone.

### Scalar parsing and primitive bounds

The Python target also checks the unsafe string/byte indexing and mutation
primitives. Invalid offsets raise the same `Invalid_argument` as checked
indexing, rather than exposing Python negative indexing or native undefined
memory access.

Numeric parsers follow the OCaml 5.3.0 grammar, with 32-bit integer bounds.
Integer underscores require an initial digit after any sign and base prefix.
Float parsing removes underscores before parsing, accepts leading ASCII
whitespace, and rejects trailing whitespace. In particular, native OCaml accepts
`float_of_string "_1"` but rejects `int_of_string "_1"` and
`float_of_string "1 "`. Overflowing floats produce signed infinities.
Single-conversion formatting uses C-style alternate octal prefixes and
preserves nonfinite float case, signs, alignment, and space padding.

Numeric parser input is ASCII only. Integer parsing discards leading zeroes
before conversion, so Python's decimal digit limit does not reject an OCaml
integer whose meaningful digits fit in 32 bits. Single-conversion formatting
supports C99 `%a`/`%A` hexadecimal floats, including round-to-nearest ties-to-even
at explicit precision, subnormals, signs, and padding. Integer precision controls
digit padding and overrides the zero-width-padding flag. Malformed single
conversion formats raise OCaml `Invalid_argument`.

## Uncaught exceptions

Generated Python modules execute their top-level code in module global scope.
When executed as `__main__`, an uncaught `CamlError` flushes stdout, reports
`Fatal error: exception ...` on stderr, and exits with status 2 without a Python
traceback. Imports propagate the original `CamlError`; Python bugs and process
control exceptions propagate in both modes.

Exception text uses constructor names without the runtime's generative `/N`
suffix. Payload fields follow Lam descriptor order, including inline records.
Strings use OCaml `%S` byte escapes, immediate values print as integers, floats
use OCaml `string_of_float`, and other payloads print as `_`. The Py.Exn.Error foreign
exception wrapper prints its Python type and message. Output bypasses text
encoding restrictions when stderr has a binary buffer.

Exception text follows native OCaml 5.3.0 `Printexc.to_string`, including
`Out of memory`, `Stack overflow`, and location sentences for assertion/match
failures. The native executable's default fatal handler uses different text for
these special cases; comparisons install a native handler using
`Printexc.to_string`. Constant polymorphic variants print their OCaml tag hash
and absent options print `0`. Foreign Python messages preserve surrogateescaped
bytes and escape other lone surrogates so reporting does not fail to encode.

## Evaluation order

OCaml leaves function and functor argument evaluation order unspecified.
For non-inlined multi-argument calls, Melange Python evaluates arguments
left-to-right, matching Melange JavaScript. Native OCaml 5.3.0 evaluates them
right-to-left. Inlined applications retain the let-binding order produced by
the frontend and Lam passes, so code must not depend on argument effect order.
Use explicit sequential let bindings when an order is required.

The separate-unit functor regression in
`tests/packages/functors/evaluation_order` applies
`F.F (struct let x = print_int 1; 1 end)
     (struct let x = print_int 2; 2 end)`,
where `F` prints `3` in its body and returns `A.x + B.x`. Printing the result
produces `1233` in Python and `2133` in native OCaml 5.3.0. Both follow
OCaml's unspecified argument order; this difference does not call for changing
the Python `Lapply` evaluation order.

### Python external operations

Tagged Python externals support module calls and values, receiver-first methods,
and attribute reads and writes. OCaml operands are evaluated once, left to
right, before foreign member resolution. Labels select positional parameters in
declaration order. Unlabelled unit call arguments execute for effects and are
erased; labelled unit arguments pass Python `None`. Every absent optional
parameter passes `None`, including middle and trailing positions. Present
optional parameters unwrap exactly one OCaml option layer, including receivers
and setter values; required option parameters retain their representation. Unit results execute the operation
once and discard its result. Partial and higher-order applications retain the
OCaml external arity, including erased unit parameters. A resolved function
result contributes parameters to the external declaration; a polymorphic result
can instead be instantiated to an OCaml function and applied after the call.
Foreign operations convert Python Exception values to Py.Exn.Error, whose
name and message expose the original class and safe string representation.
Callable and attribute resolution and assignment are included. OCaml arguments
are evaluated first; CamlError callbacks retain their constructor and payload.
Foreign RecursionError is wrapped, while ordinary OCaml recursion exhaustion
remains Stack_overflow. KeyboardInterrupt and SystemExit propagate unchanged.

Generated module globals carry a reserved `__melange_compiled__` marker whose
value is the runtime sentinel `COMPILED_MODULE_MARKER` (checked by identity). At a
foreign boundary, recursion exhaustion originating in a compiled OCaml frame
or its runtime helpers remains `Stack_overflow`, including Python callbacks.
Foreign invocation, attribute access/assignment, and global lookup guards live
in runtime helpers, so compiled guard frames never contaminate saved Python
tracebacks. The classifier scans the traceback for marked OCaml callback frames,
even when a saved exception or failed future is raised repeatedly. An inner foreign call converts its
Python errors before an outer callback guard sees them.
Recursion originating in foreign Python remains `Py.Exn.Error`. Exception
messages canonicalize their UTF-8/surrogateescape bytes like other OCaml strings.

## Raw Python

`[%py.raw]` emits a parenthesized Python expression. `[%%py.raw]` executes a
validated, dedented statement block at its structure execution point, including
local modules. Raw identifiers use Python names and bypass OCaml renaming.
Raw code does not wrap Python exceptions at the FFI boundary.

## Lazy values and shutdown

Forced lazy cells and `Lazy.from_val` cells are transparent to structural
comparison and hashing, including nested forwarding cells. Unforced and failed
cells expose the native `Lazy_tag` (246), with one functional field. Total
`compare x x` returns zero for the same unforced/failed cell; partial equality
and relations visit its closure and raise `Invalid_argument "compare: functional
value"`. Distinct cells sharing the identical original `Lazy.from_fun` thunk
compare as zero under total comparison, while partial comparisons still raise.
Distinct thunks reject total comparison too. Malformed
forwarding cycles introduced through Python are rejected rather than looping.

A forced/from-value/nested lazy containing integer 1 hashes to 883721435 with
`caml_hash 10 100 0`, matching OCaml 5.3.0. Unforced/failed cells hash to
238980325 with `caml_hash 10 0 0`, matching the native one-field lazy header.
Full native closure hashes include ASLR-dependent code addresses, so they vary
between runs of the identical executable. As approved by the coordinator for
NAT-812 Round 2, hashing that descends into a lazy closure retains the existing
deterministic opaque callable token instead of reproducing those addresses.
The native golden suite compares the deterministic bounded cases.

Failed forcing releases the original thunk. OCaml failures cache only the
exception payload and raise fresh Python wrappers, preserving OCaml physical
exception identity without retaining each forcing caller's traceback. Foreign
Python failures retain their exception identity while a cycle-safe iterative
walk detaches tracebacks throughout causes, contexts and exception-group members.
The original unit thunk is stored directly by `Lazy.from_fun`; compiler-created
zero-argument internal lazy thunks retain their internal calling convention.

Compiled Stdlib runs `at_exit` callbacks once in reverse registration order on
explicit exit and normal process completion, then flushes channels. The Python
shutdown hook invokes a runtime callback-stack drain. Each callback slot is
popped/cleared before invocation. Reentrant `exit N` directly drains callbacks
through at most 32 active drain levels, preserving OCaml exception handlers
around those exit calls. An older callback's exception can return to a nearby
`try exit 7 with Failure ...`, or become the cached exception of a forcing
lazy value.

Deeper reentrant chains raise a private Python `BaseException` control signal
to the depth-32 drain and use heap-resident snapshot lists plus a pending exit
status. This bounds Python stack depth without `sys.setrecursionlimit`.
Handlers in the deeper trampolined portion are not resumed; callback failures
propagate through the bounded direct frames. New registrations run before older
pending callbacks, and a deeper exit overrides an earlier pending status.
Native goldens cover 2,500 handlers, an outer catching handler, and an OCaml
`try exit 7 with _` that must not catch process exit itself.
New callbacks registered by a returning callback are not part of its original
drain snapshot, matching native OCaml.

A callback failure propagates from `do_at_exit`. The fatal handler tries the
remaining stack once, suppresses a secondary callback failure, then reports the
original exception and exits 2. A callback's `exit N` overrides that failure.
At normal Python shutdown, explicit exit statuses and uncaught OCaml failures
flush all channels/host streams and use `os._exit` to prevent CPython atexit
from ignoring their status. Normal successful completion returns cleanly,
preserving embedded-Python teardown. Uncaught OCaml exceptions consult compiled Printexc's registered `to_string` hook;
printer failures fall back to earlier registered printers or default formatting.


Fatal program handling is scoped to the generated compiled __main__ boundary.
Its module-scope try suite catches Exception only; imports immediately rethrow
unchanged, and KeyboardInterrupt/SystemExit bypass it. Main failures retry the
remaining OCaml callbacks once before any diagnostic. An overriding callback
exit raises ordinary SystemExit(N). OCaml failures print through Printexc and
raise SystemExit(2); raw Python failures bare-raise the original exception so
the unchanged host exception machinery prints its traceback and exits 1.
All these paths allow Python host atexit cleanup to run.

Importing Stdlib never installs or changes a process-wide sys.excepthook.
InteractiveConsole errors remain handled by the host; host ValueError cleanup
and native KeyboardInterrupt SIGINT status are preserved. The normal OCaml
atexit hook returns cleanly for empty/successful callback lists. Hard exit is
used only to enforce an abnormal outcome from an OCaml callback during actual
interpreter teardown. Secondary callback failures are suppressed; a pending
callback exit overrides the original failure before any diagnostic.
The compiled subprocess tests cover the full raw-error matrix on normal return
and explicit exit, including host cleanup after compiled-main failures.

Lazy forcing never caches SystemExit or the private reentrant-exit signal.
It restores the unforced state and rethrows process control. Genuine OCaml
callback failures still cache their original exception payload. The host keeps
its original exception-display hook and teardown lifecycle. Subprocess tests
cover cleanup registered before and after importing Stdlib, handled console
errors, custom host reporters, imported-module failures, and SIGINT status.
