# SPDX-License-Identifier: MIT
"""Signed 64-bit two's-complement operations."""
import builtins
import math
import re
import struct
from . import caml_int32
from .caml_exceptions import CamlError, Division_by_zero
from .caml_format import _format_spec, _sign, _pad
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
    # OCaml reserves space in its numeric format buffer for the C suffix.
    if len(fmt) >= 30:
        invalid("format_int: format too long")
    # OCaml accepts integer length modifiers; the runtime entry point, rather
    # than the modifier, determines the integer width.
    fmt = re.sub(r"[lLn]([diuxXo])$", r"\1", fmt)
    flags, width, precision, conversion = _format_spec(fmt, "diuxXo", "format_int")
    signed = conversion in "di"
    n = wrap(n) if signed else n & _MASK
    prefix = _sign(n, flags) if signed else ""
    digits = builtins.format(abs(n), {"d": "d", "i": "d", "u": "d", "x": "x", "X": "X", "o": "o"}[conversion])
    if precision == 0 and n == 0:
        digits = ""
    digits = digits.rjust(precision or 0, "0")
    if "#" in flags:
        if conversion == "o" and not digits.startswith("0"):
            digits = "0" + digits
        elif conversion in "xX" and n != 0:
            prefix = "0x" if conversion == "x" else "0X"
    return _pad(prefix, digits, flags, width, zero=precision is None)
