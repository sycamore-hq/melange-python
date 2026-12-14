# SPDX-License-Identifier: MIT
import pytest
from melange_runtime import caml_lazy as lazy, caml_compare as cmp
from melange_runtime.caml_hash import caml_hash
from melange_runtime.caml_exceptions import CamlError, Not_found


def cell(value, done=False):
    return {"LAZY_DONE": done, "VAL": value}


def failed():
    def thunk():
        raise CamlError(Not_found)
    value = cell(thunk)
    with pytest.raises(CamlError):
        lazy.caml_lazy_force(value)
    return value


def test_forced_forwarding_and_native_hash():
    value = cell(1, True)
    forced = cell(lambda: 1)
    lazy.caml_lazy_force(forced)
    nested = cell(value, True)
    for item in (value, forced, nested):
        assert cmp.caml_compare(item, 1) == 0
        assert cmp.caml_equal(item, 1)
        assert caml_hash(10, 100, 0, item) == 883721435
    for _ in range(10000):
        nested = cell(nested, True)
    assert cmp.caml_compare(nested, 1) == 0
    assert caml_hash(10, 100, 0, nested) == 883721435


def test_lazy_tag_shape_comparison_and_hash():
    unforced = cell(lambda: 3)
    bad = failed()
    value = cell(2, True)
    for item in (unforced, bad):
        assert cmp.caml_lessthan(value, item)
        assert not cmp.caml_lessthan(item, value)
        assert cmp.caml_compare(value, item) == -1
        assert cmp.caml_compare(item, value) == 1
        assert not cmp.caml_equal(item, value)
        assert cmp.caml_compare(item, item) == 0
        for partial in (cmp.caml_equal, cmp.caml_lessthan):
            with pytest.raises(CamlError, match="Invalid_argument"):
                partial(item, item)
        assert caml_hash(10, 0, 0, item) == 238980325
        assert caml_hash(0, 100, 0, item) == 0
        # Full closure hashes deliberately use our deterministic opaque token.
        assert caml_hash(10, 100, 0, item) == caml_hash(10, 100, 0, unforced)
    for compare in (cmp.caml_compare, cmp.caml_equal):
        with pytest.raises(CamlError):
            compare(unforced, bad)
        with pytest.raises(CamlError):
            compare(bad, failed())


def test_forwarding_cycle_is_bounded():
    value = cell(None, True)
    value["VAL"] = value
    with pytest.raises(CamlError):
        cmp.caml_compare(value, 1)
    with pytest.raises(CamlError):
        caml_hash(10, 100, 0, value)


@pytest.mark.parametrize("value, order", [(None, -1), (True, -1), (1.5, 1), ("x", 1), ((1, 2), -1)])
def test_native_lazy_tag_order_against_other_values(value, order):
    unforced = cell(lambda: value)
    assert cmp.caml_compare(cell(value, True), unforced) == order
    assert cmp.caml_compare(unforced, cell(value, True)) == -order
