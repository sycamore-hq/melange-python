# SPDX-License-Identifier: MIT
"""Package markers and runtime names must work on case-insensitive filesystems."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('init_package', ROOT / 'scripts/init-python-package.py')
PACKAGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGE)


def case_collisions(root):
    collisions = []
    for directory in [root, *(p for p in root.rglob('*') if p.is_dir())]:
        seen = {}
        for path in sorted(directory.iterdir()):
            key = path.name.casefold()
            if key in seen:
                collisions.append((seen[key], path))
            seen[key] = path
    return collisions


def test_runtime_case_collisions():
    assert case_collisions(ROOT / 'runtime/python/melange_runtime') == []


def test_collision_detector(tmp_path):
    nested = tmp_path / 'shim'
    nested.mkdir()
    (nested / 'Foo.py').touch()
    (nested / 'foo.py').touch()
    (tmp_path / 'Module').mkdir()
    (tmp_path / 'module').touch()
    assert case_collisions(tmp_path) == [
        (tmp_path / 'Module', tmp_path / 'module'),
        (nested / 'Foo.py', nested / 'foo.py'),
    ]


def test_package_marker(tmp_path):
    package = tmp_path / 'nested/pkg'
    PACKAGE.init_package(package)
    marker = package / '__init__.py'
    content = marker.read_bytes()
    PACKAGE.init_package(package)
    assert marker.read_bytes() == content
    marker.write_text('"""Custom initializer."""\n')
    PACKAGE.init_package(package)
    assert marker.read_text() == '"""Custom initializer."""\n'
