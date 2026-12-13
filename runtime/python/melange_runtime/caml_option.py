# SPDX-License-Identifier: MIT
"""Options: absence has its own sentinel, distinct from unit (Python None)."""

from dataclasses import dataclass

NONE = object()


@dataclass(frozen=True, slots=True)
class SomeBox:
    depth: int

    def __post_init__(self):
        if type(self.depth) is not int or self.depth < 0:
            raise ValueError("invalid option depth")


def none():
    """Return the process-wide absence sentinel."""
    return NONE


def some(x):
    if x is NONE:
        return SomeBox(0)
    if type(x) is SomeBox:
        return SomeBox(x.depth + 1)
    return x


def val_from_option(x):
    """Remove one Some layer; the caller has already established presence."""
    if type(x) is SomeBox:
        return NONE if x.depth == 0 else SomeBox(x.depth - 1)
    return x


def is_not_none(x):
    return x is not NONE
