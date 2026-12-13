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


def test_constant_polyvariant_hash_collision():
    from melange_runtime.caml_polyvar import _PolyTag, hash_variant

    left, right = _PolyTag("TagaByhPYOm"), _PolyTag("TageaMIUBgY")
    assert str(left) != str(right)
    assert left.ocaml_hash == right.ocaml_hash == hash_variant("TagaByhPYOm")
    assert caml_phys.equal(left, right)
    assert not caml_phys.not_equal(left, right)


def test_constant_polyvariants_do_not_depend_on_interning():
    from melange_runtime.caml_polyvar import _PolyTag

    left, right = _PolyTag("foo_" + str(1)), _PolyTag("foo_1")
    assert left is not right
    assert caml_phys.equal(left, right)
    assert not caml_phys.not_equal(left, right)
    assert not caml_phys.equal(left, _PolyTag("foo_2"))
    assert caml_phys.not_equal(left, _PolyTag("foo_2"))


def test_constant_polyvariants_are_distinct_from_plain_strings():
    from melange_runtime.caml_polyvar import _PolyTag

    tag, text = _PolyTag("x"), str("x")
    for left, right in [(tag, text), (text, tag)]:
        assert not caml_phys.equal(left, right)
        assert caml_phys.not_equal(left, right)


def test_variant_hash_uses_signed_ocaml_bytes():
    from melange_runtime.caml_polyvar import hash_variant

    assert hash_variant("") == 0
    assert hash_variant("A") == 65
    assert hash_variant("Success") == 94326179
    assert hash_variant("TagaByhPYOm") == -520514415
    assert hash_variant("TageaMIUBgY") == -520514415
