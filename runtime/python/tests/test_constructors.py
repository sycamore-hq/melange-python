# SPDX-License-Identifier: MIT
"""Constructor descriptors and polyvariant runtime boundaries (ADR 0002)."""
from melange_runtime import caml_block, caml_phys, caml_polyvar


def test_variant_descriptor_excludes_tag():
    value = caml_block.variant(2, ("_0", "_1"), (7, "s"))
    assert value == {"TAG": 2, "_0": 7, "_1": "s"}
    assert value.ocaml_tag == 2
    assert value.ocaml_fields == ("_0", "_1")
    assert caml_block.field(value, 0) == 7
    assert caml_block.set_field(value, 1, 9) is None
    assert value["_1"] == 9


def test_inline_mutation_and_fresh_allocations():
    first = caml_block.variant(0, ("from",), (4,))
    second = caml_block.variant(0, ("from",), (4,))
    assert caml_block.set_named(first, "from", 5) is None
    assert second["from"] == 4
    assert not caml_phys.equal(first, second)


def test_payload_polyvariant_category_and_fields():
    value = caml_polyvar.poly_block("Left", (1, 2))
    assert type(value) is caml_polyvar._PolyBlock
    assert value.ocaml_kind == "poly_variant"
    assert value.ocaml_tag == 0
    assert value.ocaml_fields == ("NAME", "VAL")
    assert value.ocaml_hash == caml_polyvar.hash_variant("Left")
    assert caml_phys.equal(value["NAME"], caml_polyvar.poly_tag("Left"))
    assert caml_block.field(value, 1) == (1, 2)
    assert not caml_polyvar.is_const(value)
    assert caml_polyvar.is_const(caml_polyvar.poly_tag("Left"))
    assert not caml_polyvar.is_const("Left")
    assert caml_phys.equal(value, value)
    assert not caml_phys.equal(value, caml_polyvar.poly_block("Left", (1, 2)))
