<!-- SPDX-License-Identifier: MIT -->
# Integer width differences

Melange `int`, `int32`, and `nativeint` use signed 32-bit integers on both
JavaScript and Python targets. Native OCaml on a 64-bit host uses 63-bit `int`
values: `max_int = 2^62 - 1` and `min_int = -2^62`. The Melange bounds are
`2147483647` and `-2147483648`. Native results are therefore not the oracle for
these golden cases:

- `int_wrap`: addition, subtraction, negation, offset addition, and multiplication
  wrap modulo 2^32. In particular `2147483647 + 1` and `-(-2147483648)` both
  produce `-2147483648`. Comparisons use the resulting signed values.
- `int_bits`: shifts mask the count with `31`, including negative counts.
  Logical right shift uses 32 unsigned bits, then returns signed int32:
  `-1 lsr 1 = 2147483647`, `-1 lsr 0 = -1`, and `1 lsl 31 = -2147483648`.
  Native OCaml's logical shift instead exposes the host's wider integer bits.
- `int_divmod`: signed division truncates toward zero and remainder follows the
  dividend's sign. Dividing the Melange minimum by `-1` wraps back to the
  Melange minimum; the remainder is zero. Native OCaml can represent the
  positive quotient for this literal.

`int_divzero` and `int_modzero` exercise unused operations: the default checked
mode must raise `CamlDivisionByZero` before reaching the following print.
`expected.stderr.contains` checks the exception text while allowing traceback
paths and line numbers to vary.

With `-mel-no-check-div-by-zero`, the Python backend follows the upstream
unchecked JavaScript operations: division by zero yields integer `0` (the
JavaScript int32 coercion of infinity/NaN); modulo by zero yields float NaN
(JavaScript remainder). Nonzero division and remainder retain signed int32
wrapping and truncation toward zero. Direct lowering tests exercise both flag
values and both zero-divisor behaviors. The NaN result is confined to this
explicitly unchecked mode; it is not an ordinary OCaml integer representation.

Nonzero golden arithmetic uses `%opaque` to keep operations visible to the backend
rather than replacing them with frontend constant-folding results.
