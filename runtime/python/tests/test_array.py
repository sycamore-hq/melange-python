# SPDX-License-Identifier: MIT
import pytest
from melange_runtime import caml_array as a
from melange_runtime.caml_exceptions import CamlError


def test_creation_and_copy():
    value = []
    made = a.caml_array_make(3, value)
    assert made == [[], [], []] and made[0] is value
    assert a.caml_array_create_float(2) == [0.0, 0.0]
    assert a.caml_floatarray_create(2) == [0.0, 0.0]
    assert a.caml_floatarray_make(2, 1.5) == [1.5, 1.5]
    assert a.caml_array_sub(made, 3, 0) == []
    assert a.caml_array_sub(made, 0, 3) is not made
    assert a.caml_array_append([1], [2]) == [1, 2]
    assert a.caml_array_concat(0) == []
    assert a.caml_array_concat({"hd": [1], "tl": {"hd": [2, 3], "tl": 0}}) == [1, 2, 3]


@pytest.mark.parametrize("pos,length", [(-1, 1), (0, -1), (3, 1), (4, 0), (1, 3)])
@pytest.mark.parametrize("operation", ["sub", "fill", "blit_src", "blit_dst"])
def test_ranges(pos, length, operation):
    original = [1, 2, 3]
    with pytest.raises(CamlError) as exc:
        if operation == "sub":
            a.caml_array_sub(original, pos, length)
        elif operation == "fill":
            a.caml_array_fill(original, pos, length, 0)
        elif operation == "blit_src":
            a.caml_array_blit(original, pos, original, 0, length)
        else:
            a.caml_array_blit(original, 0, original, pos, length)
    assert exc.value.value["_1"] == "Array." + operation.split("_")[0]
    assert original == [1, 2, 3]


@pytest.mark.parametrize("index", [-100, -1, 3, 100])
def test_indices(index):
    values = [1, 2, 3]
    for fn, args in [(a.caml_array_get, (values, index)),
                     (a.caml_array_set, (values, index, 4)),
                     (a.get_unchecked, (values, index)),
                     (a.set_unchecked, (values, index, 4))]:
        with pytest.raises(CamlError) as exc:
            fn(*args)
        assert exc.value.value["_1"] == "index out of bounds"
    assert values == [1, 2, 3]


def test_mutation():
    values = [1, 2, 3, 4]
    a.caml_array_blit(values, 0, values, 1, 3)
    assert values == [1, 1, 2, 3]
    a.caml_floatarray_blit(values, 1, values, 0, 3)
    assert values == [1, 2, 3, 3]
    a.caml_array_fill(values, 1, 2, 9)
    assert values == [1, 9, 9, 3]
    assert a.caml_array_set(values, 0, 7) is None
    assert a.caml_array_get(values, 0) == 7
    a.caml_array_blit(values, 4, values, 4, 0)
    a.caml_array_fill(values, 4, 0, 0)
    assert len(values) == 4


@pytest.mark.parametrize("fn", [a.caml_array_make, a.caml_floatarray_make])
def test_negative_make(fn):
    with pytest.raises(CamlError) as exc:
        fn(-1, 0)
    assert exc.value.value["_1"] == "Array.make"


@pytest.mark.parametrize("fn", [a.caml_array_create_float, a.caml_floatarray_create])
def test_negative_float_create(fn):
    with pytest.raises(CamlError) as exc:
        fn(-1)
    assert exc.value.value["MEL_EXN_ID"] == "Invalid_argument"
    assert exc.value.value["_1"] == "Float.Array.create"
