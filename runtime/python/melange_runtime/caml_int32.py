"""Signed 32-bit operations for Melange int, int32, and nativeint values."""

# SPDX-License-Identifier: MIT

import math
import struct

from .caml_exceptions import CamlError, Division_by_zero

MIN_INT = -(1 << 31)
MAX_INT = (1 << 31) - 1
_MASK = (1 << 32) - 1


def is_int(x: object) -> bool:
    """Recognize OCaml immediate integers without treating Python bool as int."""
    return type(x) is int


def to_int32(x: int | float) -> int:
    """JavaScript ToInt32: truncate finite floats and coerce NaN/infinity to 0."""
    if isinstance(x, float):
        if not math.isfinite(x):
            return 0
        x = int(x)
    return ((x & _MASK) ^ (1 << 31)) - (1 << 31)


def add(a: int, b: int) -> int:
    return to_int32(a + b)


def sub(a: int, b: int) -> int:
    return to_int32(a - b)


def neg(a: int) -> int:
    return to_int32(-a)


def mul(a: int, b: int) -> int:
    return to_int32(a * b)


def _quotient(a: int, b: int) -> int:
    # The caller normalizes operands; keep the quotient unwrapped for mod_.
    if b == 0:
        raise CamlError(Division_by_zero)
    magnitude = abs(a) // abs(b)
    return -magnitude if (a < 0) != (b < 0) else magnitude


def div(a: int, b: int) -> int:
    """Divide toward zero; MIN_INT / -1 wraps to MIN_INT."""
    return to_int32(_quotient(to_int32(a), to_int32(b)))


def mod_(a: int, b: int) -> int:
    """Return the remainder with the dividend's sign (or zero)."""
    a, b = to_int32(a), to_int32(b)
    return a - _quotient(a, b) * b


def land(a: int, b: int) -> int:
    return to_int32(to_int32(a) & to_int32(b))


def lor(a: int, b: int) -> int:
    return to_int32(to_int32(a) | to_int32(b))


def lxor(a: int, b: int) -> int:
    return to_int32(to_int32(a) ^ to_int32(b))


def lnot(a: int) -> int:
    return to_int32(~to_int32(a))


def lsl(a: int, n: int) -> int:
    return to_int32(to_int32(a) << (to_int32(n) & 31))


def asr(a: int, n: int) -> int:
    return to_int32(a) >> (to_int32(n) & 31)


def lsr(a: int, n: int) -> int:
    """Shift in zero bits, then return a signed int32 (including at n = 0)."""
    return to_int32((to_int32(a) & _MASK) >> (to_int32(n) & 31))


imul = mul
mod = mod_
band = logand = land
bor = logor = lor
bxor = logxor = lxor
bnot = lognot = lnot


def div_unchecked(a: int, b: int) -> int:
    """Match JavaScript (a / b) | 0 when division checks are disabled."""
    a, b = to_int32(a), to_int32(b)
    return 0 if b == 0 else div(a, b)


def mod_unchecked(a: int, b: int) -> int | float:
    """Match JavaScript remainder, including NaN for a zero divisor."""
    # Remainder propagates NaN; unlike bitwise operations it has no final
    # ToInt32 coercion in the upstream unchecked JavaScript lowering.
    if any(isinstance(x, float) and math.isnan(x) for x in (a, b)):
        return float("nan")
    a, b = to_int32(a), to_int32(b)
    return float("nan") if b == 0 else mod_(a, b)


def compare(a, b):
    return (a > b) - (a < b)


def bswap(x):
    return int.from_bytes((x & _MASK).to_bytes(4, "little"), "big", signed=True)


def bits_of_float(x):
    try:
        packed = struct.pack("<f", x)
    except OverflowError:
        packed = struct.pack("<f", math.copysign(math.inf, x))
    return struct.unpack("<i", packed)[0]


def float_of_bits(x):
    return struct.unpack("<f", struct.pack("<I", x & _MASK))[0]


of_float = to_int32
to_float = float
