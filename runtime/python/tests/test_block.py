# SPDX-License-Identifier: MIT
import pytest

from melange_runtime import caml_block, caml_phys, caml_ref


def test_descriptor_order_is_independent_of_dictionary_order():
    block = caml_block.Block({"a": 2, "0": 3, "class": 1}, tag=7,
                             fields=("class", "a", "0"))
    assert [caml_block.field(block, i) for i in range(3)] == [1, 2, 3]
    assert caml_block.set_field(block, 0, 9) is None
    assert block["class"] == 9
    assert caml_block.set_named(block, "0", 8) is None
    assert block["0"] == 8
    assert block.ocaml_tag == 7
    assert block.ocaml_fields == ("class", "a", "0")
    assert not hasattr(block, "__dict__")
    assert caml_block.field((4, 5), 1) == 5


def test_duplicate_preserves_all_entries_and_descriptor_but_shares_children():
    cell = caml_ref.make(1)
    nested = caml_block.make(0, ("mutable",), (2,))
    original = caml_block.Block({"a": cell, "b": nested, "extra": 3},
                                tag=13, fields=("b", "a"), kind="custom")
    copy = caml_block.duplicate(original)
    assert copy == original
    assert not caml_phys.equal(copy, original)
    assert caml_phys.not_equal(copy, original)
    assert copy.ocaml_tag == 13
    assert copy.ocaml_fields == ("b", "a")
    assert copy.ocaml_kind == "custom"
    copy["extra"] = 4
    copy["a"]["contents"] = 8
    copy["b"]["mutable"] = 9
    assert original["extra"] == 3
    assert original["a"]["contents"] == 8
    assert original["b"]["mutable"] == 9
    assert caml_phys.equal(copy["a"], cell)
    assert isinstance(cell, caml_block.Block)
    assert caml_phys.equal(cell, cell)
    assert not caml_phys.equal(cell, caml_ref.make(8))


def test_make_preserves_exact_field_names_and_order():
    block = caml_block.make(4, ("from", "0", "class"), (1, 2, 3))
    assert list(block) == ["from", "0", "class"]
    assert block.ocaml_fields == ("from", "0", "class")
    assert block.ocaml_tag == 4
    with pytest.raises(ValueError):
        caml_block.make(0, ("x",), ())


def test_tuple_physical_equality_uses_identity():
    left, right = tuple([1, 2]), tuple([1, 2])
    assert caml_phys.equal(left, left)
    assert not caml_phys.equal(left, right)
