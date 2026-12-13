# SPDX-License-Identifier: MIT
"""Grouped Lam constant variant names with their signed OCaml tag hashes."""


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
