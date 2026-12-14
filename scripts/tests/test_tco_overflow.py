# SPDX-License-Identifier: MIT
"""Real compiled overflow, recursion-limit invariance, and CI guard regressions."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / 'scripts/check-no-recursion-limit.py'
# Split the mutator's spelling so this test contains no forbidden source token.
MUTATOR = 'set' + 'recursionlimit'
C_MUTATOR = 'Py_Set' + 'RecursionLimit'


def run_checker(root):
    return subprocess.run([sys.executable, str(root / 'scripts' / CHECKER.name)],
                          cwd=root, text=True, capture_output=True)


def test_clean_repository():
    result = run_checker(ROOT)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('filename,source', [
    ('runtime.py', f'import sys\nsys.{MUTATOR}(200000)\n'),
    ('alias.py', f'from sys import {MUTATOR} as change\nchange(200000)\n'),
    ('lookup.py', f'import sys\ngetattr(sys, "{MUTATOR}")(200000)\n'),
    ('raw.ml', f'let () = [%py.raw "sys.{MUTATOR}(200000)"]\n'),
    ('fixture.t', f'  $ python3 -c \"import sys; sys.{MUTATOR}(200000)\"\n'),
    ('raw.re', f'[%py.raw {{|sys.{MUTATOR}(200000)|}}];\n'),
    ('native.c', f'void bad(void) {{ {C_MUTATOR}(200000); }}\n'),
    ('shell.sh', f'python3 -c "import sys; sys.{MUTATOR}(200000)"\n'),
])
def test_guard_rejects_tracked_source(tmp_path, filename, source):
    (tmp_path / 'scripts').mkdir()
    shutil.copyfile(CHECKER, tmp_path / 'scripts' / CHECKER.name)
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    assert run_checker(tmp_path).returncode == 0
    (tmp_path / filename).write_text(source)
    subprocess.run(['git', 'add', filename], cwd=tmp_path, check=True)
    result = run_checker(tmp_path)
    assert result.returncode == 1, result
    line = 2 if filename in {'runtime.py', 'lookup.py'} else 1
    assert f'{filename}:{line}: recursion limit mutator forbidden' in result.stderr


@pytest.mark.parametrize('filename', [
    'rules.mk', 'rules.mak', 'rules.make', 'rules.MK',
    'GNUmakefile', 'BSDmakefile', 'makefile', 'Makefile.local',
    'makefile.local', 'GNUmakefile.local', 'BSDmakefile.local',
    'dune', 'dune-project', 'dune-workspace', 'dune.inc', 'dune.local',
    'build.yml', 'build.yaml',
])
def test_guard_rejects_build_files(tmp_path, filename):
    (tmp_path / 'scripts').mkdir()
    shutil.copyfile(CHECKER, tmp_path / 'scripts' / CHECKER.name)
    (tmp_path / 'Makefile').write_text(
        f'check-no-recursion-limit:\n\t{sys.executable} scripts/{CHECKER.name}\n'
        f'include {filename}\n')
    # Never execute the mutator. The included recipe must fail the CI guard.
    (tmp_path / filename).write_text(
        f'probe:\n\tpython3 -c "import sys; sys.{MUTATOR}(5000)"\n')
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    result = run_checker(tmp_path)
    assert result.returncode == 1, result
    assert f'{filename}:2: recursion limit mutator forbidden' in result.stderr
    if filename == 'rules.mk':
        result = subprocess.run(['make', 'check-no-recursion-limit'], cwd=tmp_path,
                                text=True, capture_output=True)
        assert result.returncode != 0, result
        assert 'rules.mk:2: recursion limit mutator forbidden' in result.stderr


@pytest.mark.parametrize('sandbox', ['copy', 'symlink'])
def test_isolated_overflow_build(sandbox):
    environment = os.environ.copy()
    environment.pop('PYTHONPATH', None)
    # Each sandbox starts with an empty build tree, cleaned even on failure.
    with tempfile.TemporaryDirectory(prefix='_build-overflow-', dir=ROOT) as directory:
        result = subprocess.run(
            ['dune', 'test', 'tests/tco/overflow', '--build-dir', directory,
             f'--sandbox={sandbox}', '--cache=disabled', '-j', '1'], cwd=ROOT, env=environment,
            text=True, capture_output=True)
        assert result.returncode == 0, result.stdout + result.stderr
        assert 'overflow' in result.stdout + result.stderr
