# SPDX-License-Identifier: MIT
"""Temporary M2 prelude. NAT-812 compiles Stdlib and removes this shim."""

import builtins as _builtins
import math as _math
import sys as _sys

from .. import caml_exceptions as _exceptions, caml_format as _format
from ..caml_block import Block as _Block
from ..caml_int32 import to_int32 as _to_int32

__all__ = [
    "print_endline", "print_string", "print_int", "print_float", "print_newline",
    "print_char", "string_of_int", "string_of_float", "string_of_bool",
    "int_of_string", "failwith", "invalid_arg", "fst", "snd", "abs", "min",
    "max", "max_int", "min_int", "Exit", "ignore", "append",
]
max_int = 2147483647
min_int = -2147483648
# The pinned prelude declares Exit as its first generative exception.
_exit_id = "Stdlib.Exit/1"
Exit = _exceptions.nullary(_exit_id)


def print_string(s):
    stream = _sys.stdout
    if hasattr(stream, "buffer"):
        stream.flush()
        stream.buffer.write(s.encode("utf-8", "surrogateescape"))
    else:
        stream.write(s)


def print_endline(s):
    print_string(s)
    print_newline(None)


def print_newline(_unit):
    print_string("\n")
    _sys.stdout.flush()


def print_char(c):
    print_string(bytes((c,)).decode("utf-8", "surrogateescape"))


def string_of_int(n):
    return _format.format_int("%d", n)


def string_of_float(n):
    s = _format.format_float("%.12g", n)
    return s + "." if all(c in "-0123456789" for c in s) else s


def string_of_bool(b):
    return "true" if b else "false"


def int_of_string(s):
    return _format.int_of_string(s)


def print_int(n):
    print_string(string_of_int(n))


def print_float(n):
    print_string(string_of_float(n))


def _raise(name, message):
    raise _exceptions.CamlError(_Block({"MEL_EXN_ID": name, "_1": message},
                                     tag=0, fields=("MEL_EXN_ID", "_1")))


def failwith(message):
    _raise("Failure", message)


def invalid_arg(message):
    _raise("Invalid_argument", message)


def fst(pair):
    return pair[0]


def snd(pair):
    return pair[1]


def abs(n):
    return _to_int32(_builtins.abs(n))


def ignore(_value):
    return None


def _compare(a, b):
    """M2 structural ordering, using descriptors rather than dictionary keys."""
    pending = [(a, b)]
    while pending:
        a, b = pending.pop()
        if callable(a) or callable(b):
            invalid_arg("compare: functional value")
        if isinstance(a, _Block) != isinstance(b, _Block):
            return 1 if isinstance(a, _Block) else -1
        if isinstance(a, _Block) and isinstance(b, _Block):
            if a.ocaml_tag != b.ocaml_tag:
                return (a.ocaml_tag > b.ocaml_tag) - (a.ocaml_tag < b.ocaml_tag)
            av = tuple(a[k] for k in a.ocaml_fields)
            bv = tuple(b[k] for k in b.ocaml_fields)
        elif isinstance(a, (tuple, list)) and isinstance(b, (tuple, list)):
            av, bv = a, b
        else:
            if isinstance(a, str):
                a, b = a.encode("utf-8", "surrogateescape"), b.encode("utf-8", "surrogateescape")
            if isinstance(a, float) and isinstance(b, float):
                if _math.isnan(a) or _math.isnan(b):
                    return None
            if a != b:
                return (a > b) - (a < b)
            continue
        if len(av) != len(bv):
            return (len(av) > len(bv)) - (len(av) < len(bv))
        pending.extend(reversed(tuple(zip(av, bv))))
    return 0


def min(a, b):
    order = _compare(a, b)
    return a if order is not None and order <= 0 else b


def max(a, b):
    order = _compare(a, b)
    return a if order is not None and order >= 0 else b


def append(left, right):
    heads = []
    while left != 0:
        heads.append(left["hd"])
        left = left["tl"]
    result = right
    for head in reversed(heads):
        result = _Block({"hd": head, "tl": result}, tag=0, fields=("hd", "tl"))
    return result


for _name in __all__:
    _function = globals()[_name]
    if callable(_function):
        _function._arity = 2 if _name in ("min", "max", "append") else 1
