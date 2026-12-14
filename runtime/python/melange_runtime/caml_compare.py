# SPDX-License-Identifier: MIT
"""Iterative OCaml structural comparison over ADR 0002 values.

Total comparison alone skips identical allocated values. Partial comparison
must visit them: even an aliased block can contain NaNs or functions.
"""
import math
import itertools
import weakref
from types import ModuleType, SimpleNamespace
from .caml_exceptions import constructor_id, CamlError, _ExnId
from .caml_block import Block
from .caml_array import UNINITIALIZED
from .caml_lazy import is_cell, unwrap_forward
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
_next_foreign_ordinal = itertools.count()


def _foreign_id(value):
    key = id(value)
    existing = _foreign_ordinals.get(key)
    if existing is not None and existing[0]() is value:
        return 0, existing[1]

    def discard(ref):
        entry = _foreign_ordinals.get(key)
        if entry is not None and entry[0] is ref:
            del _foreign_ordinals[key]

    try:
        ref = weakref.ref(value, discard)
    except TypeError:
        # Built-in exceptions cannot be weak-referenced. Their addresses give
        # a lifetime-safe order without retaining them or accumulating entries.
        # Addresses never enter structural hashes.
        return 1, key
    ordinal = next(_next_foreign_ordinal)
    _foreign_ordinals[key] = ref, ordinal
    return 0, ordinal


def _unwrap(value):
    while isinstance(value, CamlError):
        value = value.value
    value = unwrap_forward(value)
    # Indexed array reads project host holes to option None. Structural
    # comparison and hashing must observe the same OCaml value, without
    # rewriting the slot (getUndefined and shallow copies retain its hole).
    return NONE if value is UNINITIALIZED else value


def _logical(value):
    value = _unwrap(value)
    if isinstance(value, _ExnId):
        return _ExceptionSlot(value)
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
    if is_cell(value) or isinstance(value, (Block, tuple, list, ModuleType, SimpleNamespace, _ExceptionSlot)):
        return 6
    if type(value) is bool:
        return 7
    if type(value) is str:
        return 8
    if isinstance(value, (bytes, bytearray)):
        return 9
    if isinstance(value, BaseException):
        return 10
    raise TypeError("structural comparison: unsupported OCaml value")


class _Fields:
    """A descriptor view: discovering size never reads payload values."""
    __slots__ = ("value", "names", "module")

    def __init__(self, value, names, *, module=False):
        self.value, self.names, self.module = value, names, module

    def __len__(self):
        return len(self.names)

    def __getitem__(self, index):
        name = self.names[index]
        value = getattr(self.value, name) if self.module else self.value[name]
        if not self.module and index == 0 and name == "MEL_EXN_ID":
            return _ExceptionSlot(value)
        return value

    def __iter__(self):
        for index in range(len(self)):
            yield self[index]


def _block(value):
    if is_cell(value):
        return 246, (value["VAL"],)
    if isinstance(value, _ExceptionSlot):
        return 248, (value.ordinal,)
    if isinstance(value, Block):
        return value.ocaml_tag, _Fields(value, value.ocaml_fields)
    if isinstance(value, (tuple, list)):
        return 0, value
    if isinstance(value, (ModuleType, SimpleNamespace)):
        namespace = vars(value)
        fields = namespace.get("_mel_runtime_fields")
        if fields is None:
            exports = namespace.get("__melange_export_names")
            fields = [k for k in namespace
                      if k in exports.values()] if exports is not None else list(namespace)
        return 0, _Fields(value, fields, module=True)
    raise TypeError("structural comparison: unsupported OCaml value")


def _compare(a, b, total, *, equality=False):
    pending = [iter(((a, b),))]
    while pending:
        try:
            a, b = next(pending[-1])
        except StopIteration:
            pending.pop()
            continue
        a, b = _unwrap(a), _unwrap(b)
        if total and a is b:
            continue
        # Lazy_tag participates in native block-tag ordering. It has no
        # bookkeeping field, and differs from native immediate/float tags.
        lazy_a, lazy_b = is_cell(a), is_cell(b)
        if lazy_a != lazy_b:
            other = b if lazy_a else a
            if other is NONE or other is None or type(other) in (int, bool, _PolyTag):
                tag = -1  # all immediates precede blocks
            elif isinstance(other, (str, bytes, bytearray)):
                tag = 252
            elif isinstance(other, float):
                tag = 253
            elif callable(other):
                tag = 247
            elif type(other) is SomeBox:
                tag = 0
            else:
                tag, _ = _block(_logical(other))
            order = (246 > tag) - (246 < tag)
            if order:
                return order if lazy_a else -order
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
        if ((callable(a) and not isinstance(a, BaseException))
                or (callable(b) and not isinstance(b, BaseException))):
            invalid("compare: functional value")
        a, b = _logical(a), _logical(b)
        category_a, category_b = _category(a), _category(b)
        if category_a != category_b:
            return (category_a > category_b) - (category_a < category_b)
        if category_a == 10:
            if a is b:
                continue
            if equality:
                return 1  # distinct opaque identities; no ordering registry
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
            pending.append(zip(fields_a, fields_b))
            continue
        order = (a > b) - (a < b)
        if order:
            return order
    return 0


def caml_compare(a, b):
    return _compare(a, b, True)


def caml_equal(a, b):
    return _compare(a, b, False, equality=True) == 0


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
