# SPDX-License-Identifier: MIT
"""Exact foreign global lookup uses the executing frame's namespaces."""

import builtins
import types

import pytest

from melange_runtime import caml_ffi, caml_exceptions as exn


def lookup(namespace, name="K"):
    namespace = dict(namespace, caml_ffi=caml_ffi, name=name)
    exec("result = caml_ffi.get_global(name)", namespace)
    return namespace["result"]


def test_global_spelling_and_shadowing(monkeypatch):
    monkeypatch.setattr(builtins, "K", 2, raising=False)
    assert lookup({"K": 3, "K": None, "globals": 0}) is None
    assert lookup({"K": 3, "globals": 0}) == 2
    assert lookup({"K": 3}, "K") == 3


@pytest.mark.parametrize("module_builtins", [False, True])
def test_executing_frame_builtins(module_builtins):
    custom = dict(vars(builtins), **{"K": 3, "K": 2})
    if module_builtins:
        module = types.ModuleType("custom_builtins")
        vars(module).update(custom)
        custom = module
    assert lookup({"__builtins__": custom, "globals": 0}) == 2
    assert lookup({"__builtins__": custom, "K": None}) is None


def test_missing_global_is_name_error():
    with pytest.raises(exn.CamlError) as error:
        lookup({"K_missing": 1, "__builtins__": {}}, "K_missing")
    assert error.value.value["MEL_EXN_ID"] is exn.PY_EXN_ERROR_ID
    assert error.value.value["_1"].name == "K_missing"
