# SPDX-License-Identifier: MIT
from types import ModuleType, SimpleNamespace

from melange_runtime import caml_module


def test_defining_unit_names_survive_signature_restriction():
    module = ModuleType('B')
    module.x_prime = 1
    module.x_prime_ = 42
    module.__melange_export_names = {"x'": 'x_prime', 'x_prime': 'x_prime_'}
    assert caml_module.get(module, 'x_prime') == 42


def test_coerced_module_fields_retain_values_and_nested_identity():
    nested = SimpleNamespace()
    module = caml_module.make({'x_prime': 'x_prime', 'M': 'M'},
                              ('M', 'x_prime'), (nested, 42))
    assert isinstance(module, SimpleNamespace)
    assert caml_module.get(module, 'M') is nested
    assert caml_module.get(module, 'x_prime') == 42


def test_stdlib_alias_resolves_ocaml_names_and_exception_ids():
    from melange_runtime import caml_exceptions, curry
    from melange_runtime.shim import Stdlib

    for name in Stdlib.__all__:
        if name not in ('Exit', 'append'):
            assert caml_module.get(Stdlib, name) is getattr(Stdlib, name)
    assert caml_module.get(Stdlib, 'Exit') == 'Stdlib.Exit/1'
    assert caml_module.get(Stdlib, 'Failure') == caml_exceptions.builtin_id('Failure')
    assert curry._1(caml_module.get(Stdlib, 'not'), False) is True
    assert curry._2(caml_module.get(Stdlib, '^'), 'a', 'b') == 'ab'
    assert curry._2(caml_module.get(Stdlib, '@'), 0, 0) == 0


def test_stdlib_alias_rejects_unsupported_exports_and_internal_helpers():
    import pytest
    from melange_runtime.shim import Stdlib

    for name in ('read_line', '_compare', '_exit_id', '_builtins', '__dict__',
                 '__melange_export_names', 'append', 'concat'):
        with pytest.raises(AttributeError, match='unsupported OCaml module export'):
            caml_module.get(Stdlib, name)
