# SPDX-License-Identifier: MIT
"""Runtime installation preserves packages and prunes stale build artifacts."""
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/install-python-runtime.py'
SPEC = importlib.util.spec_from_file_location('install_runtime', SCRIPT)
INSTALLER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(INSTALLER)


def test_clean_copy_and_package_composition(tmp_path):
    source = tmp_path / 'source'
    source.mkdir()
    (source / '__init__.py').write_text('# SPDX-License-Identifier: MIT\n')
    for name in ('nested/helper.py', '__pycache__/cached.py', 'tests/fixture.py',
                 'test_bad.py', 'bad_test.py', 'bad.pyc', 'README.md'):
        path = source / name
        path.parent.mkdir(exist_ok=True)
        path.write_text('# SPDX-License-Identifier: MIT\n')
    output = tmp_path / 'package'
    subprocess.run([sys.executable, str(ROOT / 'scripts/init-python-package.py'), str(output)], check=True)
    marker = output / '__init__.py'
    marker.write_text('# custom initializer\n')
    INSTALLER.install_runtime(source, output)
    installed = output / 'melange_runtime'
    assert sorted(str(p.relative_to(installed)) for p in installed.rglob('*') if p.is_file()) == [
        '__init__.py', 'nested/helper.py']
    (installed / 'stale.py').touch()
    (installed / '__pycache__').mkdir()
    (installed / '__pycache__/cached.pyc').touch()
    (source / 'nested/helper.py').unlink()
    INSTALLER.install_runtime(source, output)
    assert list(installed.iterdir()) == [installed / '__init__.py']
    assert marker.read_text() == '# custom initializer\n'


def test_real_runtime_headers_without_shim(tmp_path):
    source = ROOT / 'runtime/python/melange_runtime'
    INSTALLER.install_runtime(source, tmp_path)
    installed = tmp_path / 'melange_runtime'
    assert not (installed / 'shim').exists()
    assert {p.relative_to(source) for p in source.rglob('*.py') if '__pycache__' not in p.parts} == {
        p.relative_to(installed) for p in installed.rglob('*.py')}
    assert all('SPDX-License-Identifier: MIT' in p.read_text() for p in installed.rglob('*.py'))
    assert 'SPDX-License-Identifier: MIT' in SCRIPT.read_text()


@pytest.mark.parametrize('kind', ['file', 'symlink'])
def test_target_conflict(tmp_path, kind):
    target = tmp_path / 'melange_runtime'
    if kind == 'file':
        target.write_text('preserve me')
    else:
        target.symlink_to(tmp_path / 'missing', target_is_directory=True)
    result = subprocess.run([sys.executable, str(SCRIPT),
        str(ROOT / 'runtime/python/melange_runtime'), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 1
    assert 'not a directory' in result.stderr
    assert 'Traceback' not in result.stderr


def test_reject_source_inside_target(tmp_path):
    source = tmp_path / 'melange_runtime/nested'
    source.mkdir(parents=True)
    (source / '__init__.py').touch()
    with pytest.raises(ValueError, match='outside'):
        INSTALLER.install_runtime(source, tmp_path)
    assert (source / '__init__.py').exists()


@pytest.mark.parametrize('nested', [False, True])
def test_symlinked_output_preserves_external_runtime(tmp_path, nested):
    external = tmp_path / 'external'
    runtime = external / 'melange_runtime'
    runtime.mkdir(parents=True)
    sentinel = runtime / 'sentinel.py'
    sentinel.write_text('EXTERNAL = "must survive"\n')
    link = tmp_path / 'linked_output'
    link.symlink_to(external, target_is_directory=True)
    # Also reject a symlinked parent, even if the output root does not exist.
    output = link / 'new_output' if nested else link
    result = subprocess.run([sys.executable, str(SCRIPT),
        str(ROOT / 'runtime/python/melange_runtime'), str(output)], capture_output=True, text=True)
    assert result.returncode == 1
    assert 'symlink' in result.stderr
    assert 'Traceback' not in result.stderr
    assert sentinel.read_text() == 'EXTERNAL = "must survive"\n'
    assert list(external.iterdir()) == [runtime]
    assert list(runtime.iterdir()) == [sentinel]


@pytest.mark.parametrize('location', ['self', 'nested', 'target'])
def test_output_overlapping_source_fails_before_mutation(tmp_path, location):
    source = tmp_path / 'melange_runtime'
    source.mkdir()
    marker = source / '__init__.py'
    marker.write_text('# SPDX-License-Identifier: MIT\n')
    output = {'self': source, 'nested': source / 'out', 'target': tmp_path}[location]
    for _ in range(2):
        result = subprocess.run([sys.executable, str(SCRIPT), str(source), str(output)],
                                capture_output=True, text=True)
        assert result.returncode == 1
        assert 'outside' in result.stderr
        assert 'Traceback' not in result.stderr
        assert list(source.iterdir()) == [marker]
        assert marker.read_text() == '# SPDX-License-Identifier: MIT\n'
