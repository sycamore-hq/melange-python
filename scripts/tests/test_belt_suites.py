# SPDX-License-Identifier: MIT
"""M6 exit check: upstream Belt cases, default recursion limit, clean sandboxes."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = 'tests/belt'
# Counts are assertions against silent loss of ported cases.
EXPECTED = {'Bs_list_test': 189, 'Bs_array_test': 147, 'Belt_option_test': 209}


def run(command):
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                            text=True, timeout=600)
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def assert_suites(dist):
    for unit, count in EXPECTED.items():
        # One interpreter measures before imports, runs the whole suite, then
        # measures again. Checking equality alone would accept a raised limit.
        result = run([sys.executable, '-c',
                      'import sys, runpy; assert sys.getrecursionlimit() == 1000; '
                      f'sys.path.insert(0, {str(dist)!r}); '
                      f'runpy.run_path({str(dist / (unit + ".py"))!r}); '
                      'assert sys.getrecursionlimit() == 1000'])
        lines = result.stdout.splitlines()
        assert len(lines) == count, result.stdout
        assert all(line.startswith('PASS ') for line in lines), result.stdout
        assert not result.stderr


def test_mt_suites_default_recursion_limit():
    run(['dune', 'test', PACKAGE])
    assert_suites(ROOT / '_build/default' / PACKAGE / 'dist')


def test_generated_rules_and_stale_detection(tmp_path):
    command = [sys.executable, 'scripts/gen_py_rules.py', '--mt-library', '--belt-library']
    run(command + ['--check', PACKAGE])
    rules = (ROOT / PACKAGE / 'dune.inc').read_text()
    assert rules.count('(sandbox always)') == 3
    assert rules.count('%{exe:../../compiler/bin/melppx.exe}') == 3
    assert '%{bin:melppx}' not in rules
    # Exercise the CLI with exactly the Belt options, corrupting only a temp copy.
    for source in (ROOT / PACKAGE).glob('*.ml'):
        shutil.copyfile(source, tmp_path / source.name)
    (tmp_path / 'dune.inc').write_text('stale\n')
    result = subprocess.run(command + ['--check', str(tmp_path)], cwd=ROOT,
                            capture_output=True, text=True)
    assert result.returncode == 1 and 'stale' in result.stderr
    assert '--belt-library' in result.stderr


@pytest.mark.parametrize('sandbox', ['copy', 'symlink'])
def test_clean_sandbox_default_recursion_limit(tmp_path, sandbox):
    build = tmp_path / 'build'
    try:
        result = run(['dune', 'build', '@tests/belt/runtest', '--force', '-j1',
                      '--cache=disabled', '--build-dir', str(build), '--sandbox', sandbox])
        lines = (result.stdout + result.stderr).splitlines()
        assert sum(line.startswith('PASS ') for line in lines) == sum(EXPECTED.values())
        assert not any(line.startswith('FAIL') for line in lines)
        assert_suites(build / 'default' / PACKAGE / 'dist')
    finally:
        shutil.rmtree(build, ignore_errors=True)
