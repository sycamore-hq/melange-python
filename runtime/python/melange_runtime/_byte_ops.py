# SPDX-License-Identifier: MIT
"""Shared little-endian OCaml byte access (native target is little-endian)."""
from .caml_string import invalid


def load(raw, index, width):
    if index < 0 or index > len(raw) - width:
        invalid("index out of bounds")
    return int.from_bytes(raw[index:index + width], "little", signed=width != 2)


def store(raw, index, value, width):
    if index < 0 or index > len(raw) - width:
        invalid("index out of bounds")
    raw[index:index + width] = (value & ((1 << (8 * width)) - 1)).to_bytes(width, "little")
