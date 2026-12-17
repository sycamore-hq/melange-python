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


def test_import_unit_preserves_sibling_and_inner_failure(tmp_path, monkeypatch):
    import importlib
    import pytest

    package = tmp_path / 'loader_probe'
    package.mkdir()
    (package / '__init__.py').touch()
    (package / 'Peer.py').write_text('value = "sibling"')
    (tmp_path / 'Peer.py').write_text('value = "top-level"')
    (tmp_path / 'Installed.py').write_text('value = "installed"')
    (package / 'Broken.py').write_text('import absent_loader_dependency')
    (tmp_path / 'Broken.py').write_text('value = "must not mask sibling error"')
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    assert caml_module.import_unit('Peer', 'loader_probe').value == 'sibling'
    assert caml_module.import_unit('Installed', 'loader_probe').value == 'installed'
    assert caml_module.import_unit('Peer', None).value == 'top-level'
    with pytest.raises(ModuleNotFoundError) as error:
        caml_module.import_unit('Broken', 'loader_probe')
    assert error.value.name == 'absent_loader_dependency'
    with pytest.raises(ModuleNotFoundError) as error:
        caml_module.import_unit('Absent', 'loader_probe')
    assert error.value.name == 'Absent'
