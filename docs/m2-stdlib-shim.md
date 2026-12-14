<!-- SPDX-License-Identifier: MIT -->
# Historical M2 Stdlib prelude

NAT-812 removed this shim. Current builds use the compiled Python Stdlib;
see [stdlib-py](../stdlib-py/README.md). The notes below describe the old bootstrap.

NAT-779 supplies `melange_runtime.shim.Stdlib`. **NAT-812 (M5.10 Compile the
prelude modules and delete the M2 shim)** removes it when Stdlib is compiled.

M2 tests may use `print_endline`, `print_string`, `print_int`, `print_float`,
`print_newline`, `print_char`, `string_of_int`, `string_of_float`,
`string_of_bool`, `int_of_string`, `failwith`, `invalid_arg`, `fst`, `snd`,
`abs`, `min`, `max`, `max_int`, `min_int`, `Exit`, `ignore`, and `(@)`.
Predefined exceptions and the existing supported scalar primitives remain
available. Other global Stdlib fields fail compilation with their member name.
The list append helper is exported as `append` in Python. All exported functions
carry `_arity`, including unit functions (one argument).

Integers wrap at 32 bits: the bounds are 2147483647 and -2147483648 and
`abs min_int = min_int`. Native golden tests check width-independent identities;
Python and Cram tests check the exact bounds. Floats use `%.12g` followed by
Stdlib's `valid_float_lexem` rule (`1.` and `-0.`). `print_newline` flushes;
character and string output preserves OCaml bytes using UTF-8/surrogateescape.
`min` and `max` use unordered float relations (a NaN encountered in comparison selects the
second operand, including inside tuples and blocks), with structural ordering of M2 tuples, lists, records and
variants based on block descriptors and bytewise string ordering.

## Pinned frontend inspection

Verified every requested name through `melpy` with `MELPY_DUMP_LAM=1` against
Melange 7.0.1-53. Taking each as a value produces:

| Member | Grouped Lam |
| --- | --- |
| `(@)`, `abs`, `max_int`, `min_int` | Stdlib module field |
| `Exit` | extension block wrapping the Stdlib field constructor ID |
| `failwith`, `invalid_arg` | Stdlib module field |
| `print_string`, `print_int`, `print_float`, `print_newline`, `print_char` | Stdlib module field |
| `string_of_float`, `string_of_bool` | Stdlib module field |
| `fst`, `snd` | one-argument function with positional field primitive |
| `ignore` | one-argument function returning unit |
| `min`, `max` | two-argument function with `caml_min` / `caml_max` |
| `print_endline` | one-argument function with console log FFI |
| `string_of_int` | one-argument function with `String` FFI |
| `int_of_string` | one-argument function with `caml_int_of_string` |

Typed direct calls additionally specialize min/max to `caml_int_*`,
`caml_float_*`, and `caml_string_*`; these share the shim implementation.
Predefined exceptions keep their existing constructor IDs. Exit uses the pinned
runtime ID `Stdlib.Exit/1` and the runtime nullary cache, so physical identity is
preserved. Imports use `_mel_stdlib`, within the compiler-reserved namespace;
source exports with that prefix are renamed by `Py_ident`.

The Python typed-tree pass preserves the normalized global
`Stdlib.string_of_int` origin as `caml_m2_string_of_int` before Lambda
translation: its erased String FFI specification is identical to
`Js.String.make`. Arbitrary String FFI calls remain unsupported. The shared
`caml_io` writer preserves bytes for both inlined `print_endline` and shim I/O,
including under `PYTHONIOENCODING=ascii:strict`. Option wrappers order before
unboxed payloads; polymorphic variants compare signed hashes, with constants
before payload blocks.

NAT-784 adds the shim's `__melange_export_names` map for signature-hidden aliases.
It maps supported OCaml fields to existing shim attributes, including `@` to
`append` and `Exit` to the constructor ID `_exit_id`; named builtin exceptions
also resolve to their shared constructor IDs. Renamed helpers `not_` and `concat`
serve `not` and `^` through module lookup and carry their curry arities.
Unsupported names, Python metadata, and private helpers are not exported by
this map. The `string_of_int` typed rewrite also compares the declaration UID,
so `module type of Stdlib` keeps the Stdlib origin even when it hides an alias
path; unrelated String FFI declarations remain rejected.
