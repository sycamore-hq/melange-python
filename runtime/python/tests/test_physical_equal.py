# SPDX-License-Identifier: MIT
import math

import pytest

from melange_runtime import caml_phys, caml_ref


@pytest.mark.parametrize(
    "left,right,expected",
    [
        (int("1001"), int("1001"), True),
        (1000, 1001, False),
        (True, True, True),
        (True, False, False),
        (True, 1, False),
        (1, True, False),
        (1, 1.0, False),
        (1.0, 1, False),
        (True, 1.0, False),
        (1.0, True, False),
        (1.0, 1.0, True),
        (0.0, -0.0, True),
        (math.inf, math.inf, True),
        (math.inf, -math.inf, False),
        (None, None, True),
        (None, 0, False),
    ],
)
def test_scalar_categories(left, right, expected):
    assert caml_phys.equal(left, right) is expected
    assert caml_phys.not_equal(left, right) is (not expected)


def test_shared_nan_obeys_ieee_equality():
    value = float("nan")
    assert not caml_phys.equal(value, value)
    assert caml_phys.not_equal(value, value)


@pytest.mark.parametrize(
    "make",
    [lambda: caml_ref.make(0), lambda: [0], lambda: {"x": 0},
     lambda: bytearray(b"x"), lambda: (lambda: 0)],
)
def test_allocated_objects_use_identity(make):
    left, right = make(), make()
    assert caml_phys.equal(left, left)
    assert not caml_phys.not_equal(left, left)
    assert not caml_phys.equal(left, right)
    assert caml_phys.not_equal(left, right)


def test_foreign_equality_is_never_called():
    class Hostile:
        def __eq__(self, other):
            raise AssertionError("physical equality must not visit fields")

    left, right = Hostile(), Hostile()
    assert caml_phys.equal(left, left)
    assert not caml_phys.equal(left, right)
    assert caml_phys.not_equal([left], [right])


def test_cyclic_blocks_do_not_recurse():
    left, right = caml_ref.make(None), caml_ref.make(None)
    left["contents"], right["contents"] = left, right
    assert caml_phys.equal(left, left)
    assert not caml_phys.equal(left, right)
