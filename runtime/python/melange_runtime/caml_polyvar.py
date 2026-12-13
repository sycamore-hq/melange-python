# SPDX-License-Identifier: MIT
"""Grouped Lam variant names, payload blocks, and signed OCaml tag hashes."""

from .caml_block import Block


def hash_variant(name):
    value = 0
    for byte in name.encode("utf-8", "surrogateescape"):
        value = (223 * value + byte) & 0x7fffffff
    return value - 0x80000000 if value > 0x3fffffff else value


class _PolyTag(str):
    __slots__ = ("_ocaml_hash",)

    def __new__(cls, name):
        value = super().__new__(cls, name)
        value._ocaml_hash = hash_variant(name)
        return value

    @property
    def ocaml_hash(self):
        return self._ocaml_hash


poly_tag = _PolyTag


class _PolyBlock(Block):
    __slots__ = ()

    def __init__(self, name, value):
        # Lam compares NAME against Const_pointer via physical equality.
        super().__init__({"NAME": poly_tag(name), "VAL": value},
                         tag=0, fields=("NAME", "VAL"), kind="poly_variant")

    @property
    def ocaml_hash(self):
        return hash_variant(self["NAME"])


poly_block = _PolyBlock


def is_const(value):
    return type(value) is _PolyTag
