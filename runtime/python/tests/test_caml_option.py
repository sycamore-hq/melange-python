# SPDX-License-Identifier: MIT
from dataclasses import FrozenInstanceError

import pytest

from melange_runtime import caml_option as o, caml_phys


@pytest.mark.parametrize("payload", [o.NONE, None, 0, False, 1, "", object()])
def test_add_and_remove_one_layer(payload):
    value = payload
    for depth in range(4):
        assert o.is_not_none(o.some(value))
        extracted = o.val_from_option(o.some(value))
        if type(value) is o.SomeBox:
            assert extracted.depth == value.depth
        else:
            assert extracted is value
        value = o.some(value)


def test_absence_and_unit():
    assert o.NONE is not None
    assert o.none() is o.NONE
    assert not o.is_not_none(o.NONE)
    assert o.some(None) is None
    assert o.some(o.some(None)) is None
    assert o.some(o.some(1)) == 1
    assert o.is_not_none(None)
    assert o.NONE == o.NONE
    assert o.NONE != None  # noqa: E711
    assert caml_phys.equal(o.NONE, o.NONE)
    assert not caml_phys.equal(o.NONE, None)


def test_nested_absence():
    value = o.NONE
    for depth in range(3):
        value = o.some(value)
        assert value.depth == depth
    for depth in (1, 0):
        value = o.val_from_option(value)
        assert value.depth == depth
    assert o.val_from_option(value) is o.NONE


@pytest.mark.parametrize("depth", [-1, True, "0", 1.0])
def test_invalid_depth(depth):
    with pytest.raises(ValueError, match="invalid option depth"):
        o.SomeBox(depth)


def test_box_identity_and_immutability():
    left, right = o.SomeBox(0), o.SomeBox(0)
    assert left == right
    assert not caml_phys.equal(left, right)
    assert caml_phys.equal(left, left)
    with pytest.raises(FrozenInstanceError):
        left.depth = 1
    assert not hasattr(left, "__dict__")
