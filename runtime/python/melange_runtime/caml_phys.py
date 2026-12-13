# SPDX-License-Identifier: MIT
"""OCaml physical equality: immediate values and allocated object identity."""


from .caml_polyvar import _PolyTag


def equal(left, right):
    # Exact categories prevent Python's bool/int/float coercion. Do this before
    # the identity check so even a shared NaN obeys IEEE equality.
    category = type(left)
    if category is _PolyTag:
        return type(right) is _PolyTag and left.ocaml_hash == right.ocaml_hash
    if category is int or category is bool or category is float:
        return category is type(right) and left == right
    # Never dispatch to a container's or foreign object's __eq__, including
    # when an object contains functions, cycles, or values that raise on ==.
    return left is right


def not_equal(left, right):
    return not equal(left, right)
