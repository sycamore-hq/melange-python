# SPDX-License-Identifier: MIT
"""Blocks with immutable Lam descriptors, as specified by ADR 0002."""


class Block(dict):
    __slots__ = ("ocaml_tag", "ocaml_fields", "ocaml_kind", "__weakref__")

    def __init__(self, values, *, tag, fields, kind="fields"):
        super().__init__(values)
        self.ocaml_tag = tag
        self.ocaml_fields = tuple(fields)
        self.ocaml_kind = kind


def make(tag, fields, values):
    return Block(zip(fields, values, strict=True), tag=tag, fields=fields)


def duplicate(block):
    return Block(block, tag=block.ocaml_tag, fields=block.ocaml_fields,
                 kind=block.ocaml_kind)


def field(block, index):
    if isinstance(block, Block):
        return block[block.ocaml_fields[index]]
    return block[index]


def set_field(block, index, value):
    key = index if isinstance(index, str) else block.ocaml_fields[index]
    block[key] = value


def set_named(block, name, value):
    block[name] = value


def variant(tag, fields, values):
    block = make(tag, fields, values)
    block["TAG"] = tag
    return block
