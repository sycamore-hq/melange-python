# SPDX-License-Identifier: MIT
"""Reference cells share the block descriptor required by ADR 0002."""

from .caml_block import Block as _Block


class Block(_Block):
    """Compatibility constructor for the original reference-cell helper."""
    __slots__ = ()

    def __init__(self, value):
        super().__init__({"contents": value}, tag=0, fields=("contents",))


def make(value):
    return Block(value)
