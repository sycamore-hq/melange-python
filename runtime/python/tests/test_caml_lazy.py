# SPDX-License-Identifier: MIT
import pytest
from melange_runtime import caml_lazy as lazy, caml_exceptions as exn


def test_cache_value_and_is_val():
    calls = []
    cell = {"LAZY_DONE": False, "VAL": lambda: calls.append(1) or 42}
    assert not lazy.caml_lazy_is_val(cell)
    assert lazy.caml_lazy_force(cell) == 42
    assert lazy.caml_lazy_force_val(cell) == 42
    assert lazy.caml_lazy_is_val(cell)
    assert calls == [1]
    for value in (None, 0, 1.5, lambda: 1):
        assert lazy.caml_lazy_is_val(value)
        assert lazy.caml_lazy_force(value) is value


def test_cached_exception_identity():
    error = exn.CamlError(exn.Not_found)
    calls = []
    def fail():
        calls.append(1)
        raise error
    cell = {"LAZY_DONE": False, "VAL": fail}
    for _ in range(2):
        with pytest.raises(exn.CamlError) as caught:
            lazy.caml_lazy_force(cell)
        assert caught.value is error
        assert caught.value.value is exn.Not_found
        assert not lazy.caml_lazy_is_val(cell)
    assert calls == [1]


def test_recursive_force_is_undefined_and_cached():
    cell = {"LAZY_DONE": False}
    cell["VAL"] = lambda: lazy.caml_lazy_force(cell)
    errors = []
    for _ in range(2):
        with pytest.raises(exn.CamlError) as caught:
            lazy.caml_lazy_force(cell)
        errors.append(caught.value)
    assert errors[0] is errors[1]
    assert exn.caml_exn_slot_name(errors[0].value) == "CamlinternalLazy.Undefined"
    assert not cell["_forcing"]
