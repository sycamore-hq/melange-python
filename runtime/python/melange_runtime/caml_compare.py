# SPDX-License-Identifier: MIT
"""Iterative OCaml structural comparison over ADR 0002 values.

Total comparison alone skips identical allocated values. Partial comparison
must visit them: even an aliased block can contain NaNs or functions.
"""
import math
from types import ModuleType, SimpleNamespace
from .caml_exceptions import constructor_id
from .caml_block import Block
from .caml_option import NONE, SomeBox
from .caml_polyvar import _PolyTag
from .caml_string import encode, invalid


def _immediate(value):
    if value is None:
        return 0
    if type(value) is _PolyTag:
        return value.ocaml_hash
    return int(value)


class _ExceptionSlot:
    __slots__ = ("ordinal",)

    def __init__(self, name):
        self.ordinal = constructor_id(name)


_foreign_ordinals = {}


def _foreign_id(value):
    key = id(value)
    if key not in _foreign_ordinals:
        # Keep the object alive so identities cannot be reused.
        _foreign_ordinals[key] = (value, len(_foreign_ordinals))
    return _foreign_ordinals[key][1]


def _logical(value):
    if isinstance(value, Block) and value.ocaml_fields == ("MEL_EXN_ID",):
        return _ExceptionSlot(value["MEL_EXN_ID"])
    return value


def _category(value):
    if value is None:
        return 2
    if type(value) is int:
        return 3
    if type(value) is _PolyTag:
        return 4
    if type(value) is float:
        return 5
    if isinstance(value, (Block, tuple, list, ModuleType, SimpleNamespace, _ExceptionSlot)):
        return 6
    if type(value) is bool:
        return 7
    if type(value) is str:
        return 8
    if isinstance(value, (bytes, bytearray)):
        return 9
    if isinstance(value, Exception):
        return 10
    raise TypeError("structural comparison: unsupported OCaml value")


def _block(value):
    if isinstance(value, _ExceptionSlot):
        return 248, (value.ordinal,)
    if isinstance(value, Block):
        fields = tuple(value[k] for k in value.ocaml_fields)
        if value.ocaml_fields and value.ocaml_fields[0] == "MEL_EXN_ID":
            fields = (_ExceptionSlot(value["MEL_EXN_ID"]),) + fields[1:]
        return value.ocaml_tag, fields
    if isinstance(value, (tuple, list)):
        return 0, value
    if isinstance(value, (ModuleType, SimpleNamespace)):
        namespace = vars(value)
        fields = namespace.get("__all__")
        if fields is None:
            exports = namespace.get("__melange_export_names")
            fields = [k for k in namespace
                      if k in exports.values()] if exports is not None else list(namespace)
        return 0, tuple(getattr(value, k) for k in fields)
    raise TypeError("structural comparison: unsupported OCaml value")


def _compare(a, b, total):
    pending = [(a, b)]
    while pending:
        a, b = pending.pop()
        if total and a is b:
            continue
        if a is NONE or b is NONE:
            if a is b:
                continue
            return -1 if a is NONE else 1
        if type(a) is SomeBox or type(b) is SomeBox:
            if type(a) is type(b):
                order = (a.depth > b.depth) - (a.depth < b.depth)
                if order:
                    return order
                continue
            return -1 if type(a) is SomeBox else 1
        if callable(a) or callable(b):
            invalid("compare: functional value")
        a, b = _logical(a), _logical(b)
        category_a, category_b = _category(a), _category(b)
        if category_a != category_b:
            return (category_a > category_b) - (category_a < category_b)
        if category_a == 10:
            if a is b:
                continue
            a, b = _foreign_id(a), _foreign_id(b)
        elif category_a in (2, 3, 4, 7):
            a, b = _immediate(a), _immediate(b)
        elif isinstance(a, float) and isinstance(b, float):
            if math.isnan(a) or math.isnan(b):
                if not total:
                    return None  # unordered, at any depth
                order = (not math.isnan(a)) - (not math.isnan(b))
                if order:
                    return order
                continue
        elif isinstance(a, (str, bytes, bytearray)) and isinstance(b, (str, bytes, bytearray)):
            a = encode(a) if isinstance(a, str) else bytes(a)
            b = encode(b) if isinstance(b, str) else bytes(b)
        else:
            tag_a, fields_a = _block(a)
            tag_b, fields_b = _block(b)
            order = (tag_a > tag_b) - (tag_a < tag_b)
            if not order:
                order = (len(fields_a) > len(fields_b)) - (len(fields_a) < len(fields_b))
            if order:
                return order
            pending.extend(zip(reversed(fields_a), reversed(fields_b)))
            continue
        order = (a > b) - (a < b)
        if order:
            return order
    return 0


def caml_compare(a, b):
    return _compare(a, b, True)


def caml_equal(a, b):
    return _compare(a, b, False) == 0


def caml_notequal(a, b):
    return not caml_equal(a, b)


def caml_lessthan(a, b):
    order = _compare(a, b, False)
    return order is not None and order < 0


def caml_lessequal(a, b):
    order = _compare(a, b, False)
    return order is not None and order <= 0


def caml_greaterthan(a, b):
    order = _compare(a, b, False)
    return order is not None and order > 0


def caml_greaterequal(a, b):
    order = _compare(a, b, False)
    return order is not None and order >= 0


def caml_min(a, b):
    return a if caml_lessequal(a, b) else b


def caml_max(a, b):
    return a if caml_greaterequal(a, b) else b
