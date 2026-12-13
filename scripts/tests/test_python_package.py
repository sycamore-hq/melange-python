# SPDX-License-Identifier: MIT
"""Package markers and runtime names must work on case-insensitive filesystems."""
import importlib.util
import subprocess
import sys

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('init_package', ROOT / 'scripts/init-python-package.py')
PACKAGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PACKAGE)


def sibling_collisions(entries):
    """Check entry names, independently of filesystem case sensitivity."""
    seen = {}
    collisions = []
    for path in sorted(entries):
        key = path.name.casefold()
        if key in seen:
            collisions.append((seen[key], path))
        seen[key] = path
    return collisions


def case_collisions(root):
    return [pair
            for directory in [root, *(p for p in root.rglob('*') if p.is_dir())]
            for pair in sibling_collisions(directory.iterdir())]


def test_runtime_case_collisions():
    assert case_collisions(ROOT / 'runtime/python/melange_runtime') == []


def test_collision_detector():
    # Synthetic entries can represent distinct paths even on APFS/NTFS.
    assert sibling_collisions([Path('Foo.py'), Path('foo.py')]) == [
        (Path('Foo.py'), Path('foo.py'))]
    assert sibling_collisions([Path('Module'), Path('module')]) == [
        (Path('Module'), Path('module'))]
    assert sibling_collisions([Path('Foo.py'), Path('other.py')]) == []


def test_nested_scan(tmp_path):
    nested = tmp_path / 'shim'
    nested.mkdir()
    (nested / 'Stdlib.py').touch()
    (tmp_path / 'stdlib.py').touch()
    assert case_collisions(tmp_path) == []


@pytest.mark.parametrize('kind', ['directory', 'dangling_symlink'])
def test_invalid_package_marker(tmp_path, kind):
    marker = tmp_path / '__init__.py'
    if kind == 'directory':
        marker.mkdir()
    else:
        marker.symlink_to(tmp_path / 'missing.py')
    with pytest.raises(ValueError, match='not a regular file'):
        PACKAGE.init_package(tmp_path)
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/init-python-package.py'),
                             str(tmp_path)], capture_output=True, text=True)
    assert result.returncode != 0
    assert 'not a regular file' in result.stderr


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
