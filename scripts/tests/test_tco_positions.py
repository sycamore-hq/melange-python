# SPDX-License-Identifier: MIT
"""Tail-position runtime, classifier, Python AST, and sandbox regressions."""
import ast
import copy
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
                            'mutual_and_stop', 'mutual_and_next_stop',
                            'mutual_or_stop', 'mutual_or_next_stop',
                            'short_circuit', 'self_short_circuit'],
    'Control_paths': ['guarded_self', 'nested_self', 'guarded_mutual',
                      'nested_mutual', 'try_failure', 'try_mutual_failure',
                      'handler_self_deep', 'handler_mutual_deep', 'try_stack_frames'],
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
    handler = control['handler_self']
    assert any(isinstance(n, ast.While) for n in ast.walk(handler))
    assert not calls(handler, {'handler_self'})
    for name in ['handler_even', 'handler_odd']:
        assert calls(control[name], {n for n in control if n.startswith('_mel_py_tco_dispatch')})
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
        assert any('handler_even/' in line and 'eligible mutual' in line for line in groups)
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


@pytest.mark.parametrize('member', ['mutual_and', 'mutual_and_next',
                                  'mutual_or', 'mutual_or_next'])
def test_mutual_short_circuit_detects_eager_operand(dist, tmp_path, member):
    # Replace exactly one inner stop branch with its recursive dispatch edge.
    # The corresponding Mt probe must fail immediately, rather than merely
    # checking the expected Boolean after an accidentally elided call.
    tree = ast.parse((dist / 'And_or_tailcall_test.py').read_text())
    steps = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
             and any(isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
                     and isinstance(stmt.value.func, ast.Name)
                     and stmt.value.func.id == 'enter_boolean' for stmt in node.body)]
    assert len(steps) == 4
    index = ['mutual_and', 'mutual_and_next', 'mutual_or', 'mutual_or_next'].index(member)
    conditions = [node for node in ast.walk(steps[index]) if isinstance(node, ast.If)
                  and isinstance(node.test, ast.Compare)
                  and len(node.test.ops) == 1
                  and isinstance(node.test.ops[0], (ast.Gt, ast.Lt))]
    assert len(conditions) == 1
    condition = conditions[0]
    if member.startswith('mutual_and'):
        condition.orelse = copy.deepcopy(condition.body)
    else:
        condition.body = copy.deepcopy(condition.orelse)
    # An exec wrapper keeps dependencies in the real dist while the mutant
    # itself and all generated temporary files stay in pytest's temp directory.
    mutant = tmp_path / 'eager_operand.py'
    mutant.write_text('import sys\nsys.path.insert(0, ' + repr(str(dist)) + ')\n'
                      + ast.unparse(ast.fix_missing_locations(tree)))
    result = subprocess.run([sys.executable, str(mutant)], cwd=tmp_path,
                            env=clean_env(), text=True, capture_output=True, timeout=15)
    assert result.returncode == 1, result.stdout + result.stderr
    assert ('FAIL ' + member + '_stop:') in result.stdout
    assert 'short-circuited recursive operand executed' in result.stdout
    assert not result.stderr
