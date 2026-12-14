# SPDX-License-Identifier: MIT
"""Signed 64-bit two's-complement operations."""
import math
import struct
from . import caml_int32
from .caml_exceptions import CamlError, Division_by_zero
from .caml_format import int64_format
from .caml_string import invalid

MIN_INT = -(1 << 63)
MAX_INT = (1 << 63) - 1
_MASK = (1 << 64) - 1


def wrap(x):
    return ((x & _MASK) ^ (1 << 63)) - (1 << 63)


def add(a, b):
    return wrap(a + b)


def sub(a, b):
    return wrap(a - b)


def mul(a, b):
    return wrap(a * b)


def neg(a):
    return wrap(-a)


def _quotient(a, b):
    if b == 0:
        raise CamlError(Division_by_zero)
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def div(a, b):
    return wrap(_quotient(wrap(a), wrap(b)))


def mod(a, b):
    a, b = wrap(a), wrap(b)
    return a - _quotient(a, b) * b


def bit_and(a, b):
    return wrap(a & b)


def bit_or(a, b):
    return wrap(a | b)


def bit_xor(a, b):
    return wrap(a ^ b)


def lsl(a, n):
    return wrap(a << (n & 63))


def asr(a, n):
    return wrap(a) >> (n & 63)


def lsr(a, n):
    return wrap((a & _MASK) >> (n & 63))


def compare(a, b):
    return (a > b) - (a < b)


of_int = of_int32 = of_nativeint = caml_int32.to_int32
to_int = to_int32 = to_nativeint = caml_int32.to_int32


def of_float(x):
    # OCaml's out-of-range float conversion is unspecified; match the native
    # x86-64 conversion's indefinite value for non-finite/out-of-range input.
    if not math.isfinite(x) or x < MIN_INT or x >= 1 << 63:
        return MIN_INT
    return int(x)


def to_float(x):
    return float(wrap(x))


def bits_of_float(x):
    return struct.unpack("<q", struct.pack("<d", x))[0]


def float_of_bits(x):
    return struct.unpack("<d", struct.pack("<Q", x & _MASK))[0]


def bswap(x):
    return int.from_bytes((x & _MASK).to_bytes(8, "little"), "big", signed=True)


def to_string(x):
    return str(wrap(x))


def format(fmt, n):
    # Preserve the native int64 format-buffer limit while sharing all
    # numeric conversions with the width-aware formatting implementation.
    if len(fmt) >= 30:
        invalid("format_int: format too long")
    return int64_format(fmt, n)
