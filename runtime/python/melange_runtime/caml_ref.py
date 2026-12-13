# SPDX-License-Identifier: MIT
"""Reference cells, with the block descriptor required by ADR 0002."""


class Block(dict):
    __slots__ = ("ocaml_tag", "ocaml_fields", "ocaml_kind")

    def __init__(self, value):
        super().__init__(contents=value)
        self.ocaml_tag = 0
        self.ocaml_fields = ("contents",)
        self.ocaml_kind = "fields"


def make(value):
    return Block(value)
