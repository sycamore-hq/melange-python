# SPDX-License-Identifier: MIT
"""Mutable OCaml byte buffers and checked copy operations."""
from . import caml_string

of_string = lambda s: bytearray(caml_string.encode(s))
to_string = caml_string.decode
length = len


def get(b, i):
    if not 0 <= i < len(b):
        caml_string.invalid("index out of bounds")
    return b[i]


def set(b, i, value):
    if not 0 <= i < len(b):
        caml_string.invalid("index out of bounds")
    b[i] = value & 255


def get_unchecked(b, i):
    return get(b, i)


def set_unchecked(b, i, value):
    set(b, i, value)


def create(n):
    if n < 0:
        caml_string.invalid("Bytes.create")
    return bytearray(n)


def _range(b, pos, n, name):
    if pos < 0 or n < 0 or pos > len(b) - n:
        caml_string.invalid(name)


def fill(b, pos, n, value):
    _range(b, pos, n, "Bytes.fill")
    b[pos:pos + n] = bytes([value & 255]) * n


def blit(src, pos, dst, offset, n):
    _range(src, pos, n, "Bytes.blit")
    _range(dst, offset, n, "Bytes.blit")
    dst[offset:offset + n] = src[pos:pos + n]


def blit_string(src, pos, dst, offset, n):
    blit(caml_string.encode(src), pos, dst, offset, n)


def compare(a, b):
    return (a > b) - (a < b)


equal = lambda a, b: a == b
notequal = lambda a, b: a != b
lessthan = lambda a, b: a < b
lessequal = lambda a, b: a <= b
greaterthan = lambda a, b: a > b
greaterequal = lambda a, b: a >= b
