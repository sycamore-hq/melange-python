# SPDX-License-Identifier: MIT
"""OCaml strings: canonical UTF-8/surrogateescape, with byte operations."""
from .caml_block import Block
from .caml_exceptions import CamlError


def invalid(message):
    raise CamlError(Block({"MEL_EXN_ID": "Invalid_argument", "_1": message},
                          tag=0, fields=("MEL_EXN_ID", "_1")))


def encode(s):
    return s.encode("utf-8", "surrogateescape")


def decode(s):
    return bytes(s).decode("utf-8", "surrogateescape")


def length(s):
    return len(encode(s))


def get(s, i):
    raw = encode(s)
    if not 0 <= i < len(raw):
        invalid("index out of bounds")
    return raw[i]


def get_unchecked(s, i):
    return get(s, i)


def add(a, b):
    return decode(encode(a) + encode(b))


def compare(a, b):
    a, b = encode(a), encode(b)
    return (a > b) - (a < b)


def equal(a, b):
    return encode(a) == encode(b)


def notequal(a, b):
    return not equal(a, b)


lessthan = lambda a, b: compare(a, b) < 0
lessequal = lambda a, b: compare(a, b) <= 0
greaterthan = lambda a, b: compare(a, b) > 0
greaterequal = lambda a, b: compare(a, b) >= 0


# caml_string_concat is the binary primitive behind OCaml (^).
concat = add


def sub(s, pos, n):
    raw = encode(s)
    if pos < 0 or n < 0 or pos > len(raw) - n:
        invalid("String.sub / Bytes.sub")
    return decode(raw[pos:pos + n])


def load_16(s, i):
    from ._byte_ops import load
    return load(encode(s), i, 2)


def load_32(s, i):
    from ._byte_ops import load
    return load(encode(s), i, 4)


def load_64(s, i):
    from ._byte_ops import load
    return load(encode(s), i, 8)
