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
mode must raise `CamlError(Division_by_zero)` before reaching the following print.
Exact `expected.stderr` and exit status 2 reject Python tracebacks and match
native OCaml. Both cases are included in `make crosscheck-native`.

With `-mel-no-check-div-by-zero`, the Python backend follows the upstream
unchecked JavaScript operations: division by zero yields integer `0` (the
JavaScript int32 coercion of infinity/NaN); modulo by zero yields float NaN
(JavaScript remainder). Nonzero division and remainder retain signed int32
wrapping and truncation toward zero. Direct lowering tests exercise both flag
values and both zero-divisor behaviors. The NaN result is confined to this
explicitly unchecked mode; it is not an ordinary OCaml integer representation.

Nonzero golden arithmetic uses `%opaque` to keep operations visible to the backend
rather than replacing them with frontend constant-folding results.

Integer operations coerce the exceptional unchecked NaN result as JavaScript
does: bitwise operators coerce each operand with ToInt32 (`NaN lor 1 = 1`),
while arithmetic coerces its result (`NaN + 1` becomes integer `0`). ToInt32
truncates finite floats toward zero and maps NaN and infinities to zero.
Unchecked remainder itself continues to propagate NaN.

`Pisout off` compares the unsigned adjusted index against a **signed** range:
`(to_int32(index + off) & 0xFFFFFFFF) > to_int32(range)`. A range of `-1`
always reports out of range, including index `0`. Lowering tests cover negative
ranges and a negative offset that wraps the minimum int32 to the maximum.

`make crosscheck-native` compares all other golden cases against OCaml 5.3.0.
The complete exclusion list in `scripts/native-crosscheck-exclusions.txt` is
`int_bits`, `int_divmod`, and `int_wrap`, for the width differences above.
Run `./scripts/crosscheck-native.sh --audit-excluded` to compile and execute
these too and require each to diverge. The M2 audit compiled all 50 cases:
47 matched byte-for-byte and only these three differed, all on stdout.
