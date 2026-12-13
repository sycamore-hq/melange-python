# SPDX-License-Identifier: MIT
"""Temporary M2 prelude. NAT-812 compiles Stdlib and removes this shim."""

import builtins as _builtins
import math as _math
import sys as _sys

from .. import caml_exceptions as _exceptions, caml_format as _format, caml_io as _io, caml_string as _string
from ..caml_block import Block as _Block
from ..caml_option import NONE as _NONE, SomeBox as _SomeBox
from ..caml_polyvar import _PolyTag, _PolyBlock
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
Exit = _exceptions.nullary("Stdlib.Exit/1")
_exit_id = Exit["MEL_EXN_ID"]


def print_string(s):
    _io.print_string(s)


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
        # Option erasure preserves presence through these ordered wrappers.
        if a is _NONE or b is _NONE:
            if a is b:
                continue
            return -1 if a is _NONE else 1
        if type(a) is _SomeBox or type(b) is _SomeBox:
            if type(a) is not type(b):
                return -1 if type(a) is _SomeBox else 1
            if a.depth != b.depth:
                return (a.depth > b.depth) - (a.depth < b.depth)
            continue
        # min/max use unordered relational comparison, not total compare:
        # even an identical closure raises once this pair is reached.
        if callable(a) or callable(b):
            invalid_arg("compare: functional value")
        # These subclasses must precede str and Block dispatch. Their names
        # are metadata; OCaml compares signed constructor hashes.
        if type(a) is _PolyTag or type(b) is _PolyTag:
            if type(a) is not type(b):
                return -1 if type(a) is _PolyTag else 1
            if a.ocaml_hash != b.ocaml_hash:
                return (a.ocaml_hash > b.ocaml_hash) - (a.ocaml_hash < b.ocaml_hash)
            continue
        if type(a) is _PolyBlock and type(b) is _PolyBlock:
            pending.extend([(a["VAL"], b["VAL"]), (a.ocaml_hash, b.ocaml_hash)])
            continue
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


# Raw OCaml module fields differ from the shim's Python API. In particular,
# exception fields contain constructor IDs, not the cached exception values.
# Keep this allowlist explicit so module lookup cannot expose Python helpers.
def not_(value):
    return not value


def concat(left, right):
    return _string.add(left, right)


not_._arity = 1
concat._arity = 2
__melange_export_names = {
    name: name for name in __all__ if name not in ("append", "Exit")
}
__melange_export_names.update({"@": "append", "^": "concat", "not": "not_",
                                 "Exit": "_exit_id"})
for _name in ("Not_found", "Failure", "Invalid_argument", "Division_by_zero",
              "End_of_file", "Match_failure", "Assert_failure", "Stack_overflow",
              "Sys_error", "Out_of_memory", "Sys_blocked_io", "Undefined_recursive_module"):
    _attribute = "_builtin_" + _name
    globals()[_attribute] = _exceptions.builtin_id(_name)
    __melange_export_names[_name] = _attribute
