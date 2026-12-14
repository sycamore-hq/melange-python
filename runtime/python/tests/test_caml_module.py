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
