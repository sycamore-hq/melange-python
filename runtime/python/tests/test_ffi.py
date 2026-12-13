# SPDX-License-Identifier: MIT
"""Exact foreign global lookup follows Python globals/builtins semantics."""

import builtins

import pytest

from melange_runtime import caml_ffi


def test_global_spelling_and_shadowing(monkeypatch):
    monkeypatch.setattr(builtins, "K", 2, raising=False)
    assert caml_ffi.global_value({"K": 3, "K": None}, "K") is None
    assert caml_ffi.global_value({"K": 3}, "K") == 2
    assert caml_ffi.global_value({"K": 3}, "K") == 3


def test_missing_global_is_name_error():
    with pytest.raises(NameError) as error:
        caml_ffi.global_value({"K_missing": 1}, "K_missing")
    assert error.value.name == "K_missing"
