# SPDX-License-Identifier: MIT
"""Tail-position runtime, classifier, Python AST, and sandbox regressions."""
import ast
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = 'tests/tco/positions'
EXPECTED = {
    'And_or_tailcall_test': ['and_tail', 'or_tail', 'mutual_and', 'mutual_or',
                            'short_circuit', 'self_short_circuit'],
    'Control_paths': ['guarded_self', 'nested_self', 'guarded_mutual',
                      'nested_mutual', 'try_failure', 'try_mutual_failure', 'try_stack_frames'],
    'Tailcall_inline_test': ['acc', 'array_to_list', 'local_deep'],
    'Test_order_tailcall': ['swap', 'dependent', 'swap_add', 'both', 'triple',
                           'f6_f7', 'bounded_boolean', 'mixed_deep', 'mixed_non_tail'],
    'Test_simple_tailcall': ['length_deep', 'mixed_length', 'non_length'],
}


def clean_env():
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    return env


def run(command, **kwargs):
    result = subprocess.run(command, cwd=ROOT, env=clean_env(), text=True,
                            capture_output=True, timeout=600, **kwargs)
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def assert_suites(dist):
    for unit, cases in EXPECTED.items():
        result = run([sys.executable, str(dist / (unit + '.py'))])
        assert result.stdout.splitlines() == ['PASS ' + name for name in cases]
        assert not result.stderr


@pytest.fixture(scope='module')
def dist():
    run(['dune', 'test', PACKAGE])
    return ROOT / '_build/default' / PACKAGE / 'dist'


def test_all_mt_suites(dist):
    assert_suites(dist)


def test_generated_rules_current():
    run([sys.executable, 'scripts/gen_py_rules.py', '--mt-library', '--check', PACKAGE])
    rules = (ROOT / PACKAGE / 'dune.inc').read_text()
    assert rules.count('(sandbox always)') == 5
    assert rules.count('--target python') == 5


@pytest.mark.parametrize('sandbox', ['copy', 'symlink'])
def test_clean_sandbox(tmp_path, sandbox):
    build = tmp_path / 'build'
    try:
        result = run(['dune', 'test', '--force', '-j1', '--cache=disabled',
                      '--build-dir', str(build), '--sandbox', sandbox, PACKAGE])
        lines = (result.stdout + result.stderr).splitlines()
        assert sorted(line for line in lines if line.startswith('PASS ')) == sorted(
            'PASS ' + case for cases in EXPECTED.values() for case in cases)
        assert not any(line.startswith('FAIL') for line in lines)
        assert_suites(build / 'default' / PACKAGE / 'dist')
    finally:
        shutil.rmtree(build, ignore_errors=True)


def functions(path):
    return {node.name: node for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, ast.FunctionDef)}


def calls(node, names):
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name) and n.func.id in names]


def test_python_tail_and_protected_calls(dist):
    boolean = functions(dist / 'And_or_tailcall_test.py')
    for name in ['f', 'or_f']:
        assert any(isinstance(n, ast.While) for n in ast.walk(boolean[name]))
        assert not calls(boolean[name], {name})
    control = functions(dist / 'Control_paths.py')
    protected = {'protected_call', 'protected_deep', 'protected_mutual', 'protected_other'}
    for name in protected:
        fn = control[name]
        assert not any(isinstance(n, ast.While) for n in ast.walk(fn))
        bodies = [n for n in ast.walk(fn) if isinstance(n, ast.Try)]
        assert bodies
        assert any(calls(ast.Module(body=n.body, type_ignores=[]), protected) for n in bodies)
    guarded = control['guarded']
    assert sum(isinstance(n, ast.While) for n in ast.walk(guarded)) >= 2
    assert not calls(guarded, {'guarded'})
    for name in ['mutual_match', 'mutual_next']:
        assert calls(control[name], {n for n in control if n.startswith('_mel_py_tco_dispatch')})
    for name in ['mutual_and', 'mutual_and_next', 'mutual_or', 'mutual_or_next']:
        assert calls(boolean[name], {n for n in boolean if n.startswith('_mel_py_tco_dispatch')})


@pytest.mark.parametrize('unit', ['control_paths', 'and_or_tailcall_test'])
def test_lam_classifier(dist, tmp_path, unit):
    source = tmp_path / (unit + '.ml')
    shutil.copyfile(ROOT / PACKAGE / source.name, source)
    env = clean_env()
    env.update(MELANGELIB=str(ROOT / '_build/default/stdlib-py/dist'),
               MELPY_DEBUG_TCO='1', MELPY_DUMP_LAM='1')
    result = subprocess.run([str(ROOT / '_build/default/compiler/bin/melc_main.exe'),
                             '--target', 'python', '-I', str(dist),
                             '-o', str(tmp_path / (unit.capitalize() + '.py')), str(source)],
                            cwd=tmp_path, env=env, text=True, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr
    groups = [line for line in result.stderr.splitlines() if line.startswith('TCO group')]
    if unit == 'control_paths':
        assert re.search(r'\(catch\s', result.stderr)
        assert re.search(r'\(exit\s+\d+', result.stderr)
        assert any('mutual_match/' in line and 'eligible mutual' in line for line in groups)
        assert any('protected_mutual/' in line and 'ineligible: non-tail call' in line for line in groups)
    else:
        for name in ['mutual_and', 'mutual_or']:
            assert any(name + '/' in line and 'eligible mutual' in line for line in groups)


def test_ports_keep_upstream_declarations():
    for name in EXPECTED:
        if name == 'Control_paths':
            continue
        filename = name[0].lower() + name[1:] + '.ml'
        original = (ROOT / 'compiler/jscomp/test' / filename).read_text()
        port = (ROOT / PACKAGE / filename).read_text()
        if name == 'Test_simple_tailcall':
            port = re.sub(r'\(\* Preserve the first, wholly tail-recursive length before upstream shadows it\. \*\)\nlet tail_length = length\n\n', '', port)
        normalized = '\n'.join(line.rstrip() for line in original.splitlines()) + '\n'
        assert normalized in port
