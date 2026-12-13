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
    _range(b, pos, n, "String.fill / Bytes.fill")
    b[pos:pos + n] = bytes([value & 255]) * n


def blit(src, pos, dst, offset, n):
    _range(src, pos, n, "Bytes.blit")
    _range(dst, offset, n, "Bytes.blit")
    dst[offset:offset + n] = src[pos:pos + n]


def blit_string(src, pos, dst, offset, n):
    raw = caml_string.encode(src)
    _range(raw, pos, n, "String.blit / Bytes.blit_string")
    _range(dst, offset, n, "String.blit / Bytes.blit_string")
    dst[offset:offset + n] = raw[pos:pos + n]


def compare(a, b):
    return (a > b) - (a < b)


equal = lambda a, b: a == b
notequal = lambda a, b: a != b
lessthan = lambda a, b: a < b
lessequal = lambda a, b: a <= b
greaterthan = lambda a, b: a > b
greaterequal = lambda a, b: a >= b


def sub(b, pos, n):
    _range(b, pos, n, "String.sub / Bytes.sub")
    return bytearray(b[pos:pos + n])


# Unsafe operations have undefined behavior outside the valid range. Sharing
# checked helpers keeps Python slice truncation/negative indexing from leaking.
def load_16(b, i):
    from ._byte_ops import load
    return load(b, i, 2)


def load_32(b, i):
    from ._byte_ops import load
    return load(b, i, 4)


def load_64(b, i):
    from ._byte_ops import load
    return load(b, i, 8)


def set_16(b, i, value):
    from ._byte_ops import store
    store(b, i, value, 2)


def set_32(b, i, value):
    from ._byte_ops import store
    store(b, i, value, 4)


def set_64(b, i, value):
    from ._byte_ops import store
    store(b, i, value, 8)


def bswap16(value):
    return ((value & 255) << 8) | ((value >> 8) & 255)
