# SPDX-License-Identifier: MIT
"""Port fidelity, isolated Dune builds, and execution on the active CPython.

The full suite is run serially under Python 3.12 and 3.14; sys.executable
also executes every compiled port on that interpreter.
"""
import hashlib
import os
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM_SHA256 = {'list': 'fe8f48df4b93be692212eb6039b70dc960004014d2b0df976ca7ea941ddd1843', 'array': 'd89879c04c38019e7787c6745671634bba790cfa0866a63aa5e53b6534c953cf', 'string': 'a3efb585fd2a17527fcd577e807e18b566bfe4bfef0616f96ad9d364c638f5e0', 'hashtbl': '7c4aeb08ac635d99b9a7f90b904e7cb9832680c7d453a5020157bab4f7b4e6bc'}
spec = importlib.util.spec_from_file_location('stdlib_status', ROOT / 'scripts/check-stdlib-status.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

EXPECTED = {
    'List_test': ['length', 'length2', 'long_length', 'sort'],
    'Array_test': ['init', 'toList', 'concat', 'make', 'sub', 'blit',
                   None, None, 'make', 'sort', 'sort_large'],
    'String_test': ['mutliple switch', 'int switch', 'escape_normal',
                    'escape_bytes', 'escape_quote', 'rev_split_by_char',
                    None, 'xsplit', 'hash'],
    'Hashtbl_test': ['simple', 'more_iterations', 'More_labels_regressionfix_374'],
}


def clean_env():
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    return env


def assert_suite(dist, unit):
    run = subprocess.run([sys.executable, str(dist / (unit + '.py'))],
                         cwd=dist, env=clean_env(), text=True, capture_output=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert not run.stderr
    lines = run.stdout.splitlines()
    assert len(lines) == len(EXPECTED[unit]), run.stdout
    for line, expected in zip(lines, EXPECTED[unit]):
        if expected is None:
            assert re.fullmatch(r'PASS File "[^"\n]+", line \d+, characters \d+-\d+', line)
        else:
            assert line == 'PASS ' + expected
    assert not any(line.startswith('FAIL') for line in lines)


@pytest.fixture(scope='module')
def dist():
    subprocess.run(['dune', 'test', 'tests/stdlib'], cwd=ROOT,
                   env=clean_env(), check=True)
    return ROOT / '_build/default/tests/stdlib/dist'


@pytest.mark.parametrize('unit', EXPECTED)
def test_port_runs_on_active_python(dist, unit):
    assert_suite(dist, unit)


def test_upstream_unchanged_and_exclusions_exact():
    readme = (ROOT / 'tests/stdlib/README.md').read_text()
    rows = re.findall(r'^\| (compiler/jscomp/test/\w+_test.ml) \| ([^|]+) \| (\d+(?:-\d+)?) \| ([^|]+) \|$', readme, re.M)
    assert len(rows) == 12
    removed = set()
    for path, case, span, reason in rows:
        assert path == 'compiler/jscomp/test/string_test.ml'
        start, _, end = span.partition('-')
        indices = set(range(int(start), int(end or start) + 1))
        assert not removed.intersection(indices)
        removed.update(indices)
        source = (ROOT / path).read_text().splitlines()
        assert case.strip() in '\n'.join(source[i - 1] for i in indices)
        assert 'JavaScript-only' in reason or 'out-of-scope upstream helper outside Stdlib' in reason
    assert removed == {56, 58, *range(78, 90)}
    for name, sha in UPSTREAM_SHA256.items():
        source = (ROOT / f'compiler/jscomp/test/{name}_test.ml').read_bytes()
        assert hashlib.sha256(source).hexdigest() == sha
        expected = source
        if name == 'string':
            expected = b''.join(line for i, line in enumerate(source.splitlines(keepends=True), 1)
                                if i not in removed)
        assert (ROOT / f'tests/stdlib/{name}_test.ml').read_bytes() == expected


def test_generated_rules_current():
    subprocess.run([sys.executable, 'scripts/gen_py_rules.py', '--mt-library',
                    '--check', 'tests/stdlib'], cwd=ROOT, check=True)


@pytest.mark.parametrize('sandbox', ['copy', 'symlink'])
def test_clean_target_only_build(tmp_path, sandbox):
    build = tmp_path / 'build'
    try:
        run = subprocess.run(['dune', 'runtest', '--force', '--display', 'verbose', '-j', '1', '--cache', 'disabled',
                        '--build-dir', str(build), '--sandbox', sandbox,
                        'tests/stdlib'], cwd=ROOT, env=clean_env(), text=True,
                       capture_output=True)
        assert run.returncode == 0, run.stdout + run.stderr
        stdlib = build / 'default/stdlib-py/dist'
        modules = checker.compiled_modules(ROOT, (ROOT / 'docs/STDLIB_STATUS.md').read_text())
        checker.verify_imports(modules, stdlib)
        dist = build / 'default/tests/stdlib/dist'
        for artifact in ['mt.cmi', 'Mt.py', '.melange-python-cmj/mt.cmj',
                         '.melange-python-cmj/list.cmj',
                         '__init__.py', 'melange_runtime/__init__.py']:
            assert (dist / artifact).is_file()
        for unit in EXPECTED:
            assert_suite(dist, unit)
    finally:
        shutil.rmtree(build, ignore_errors=True)
