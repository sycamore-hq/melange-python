# SPDX-License-Identifier: MIT
"""Compile consumers against the published synchronous Mt interface."""
import ast
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope='module')
def dist():
    subprocess.run(['dune', 'build', '@tests/mt-py/py'], cwd=ROOT, check=True)
    return ROOT / '_build/default/tests/mt-py/dist'


def compile_case(dist, tmp_path, source):
    shutil.copytree(dist, tmp_path, dirs_exist_ok=True)
    (tmp_path / 'main.ml').write_text(source)
    env = dict(os.environ, OCAML_COLOR="never", MELANGELIB=f'{dist}:{ROOT}/_build/default/stdlib-py/dist')
    env.pop('PYTHONPATH', None)
    return subprocess.run([str(ROOT / '_build/default/compiler/bin/melc_main.exe'),
                           '--target', 'python', '-o', 'Main.py', 'main.ml'],
                          cwd=tmp_path, env=env, text=True, capture_output=True)


def run_case(dist, tmp_path, source):
    compiled = compile_case(dist, tmp_path, source)
    assert compiled.returncode == 0, compiled.stderr
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    return subprocess.run([sys.executable, 'Main.py'], cwd=tmp_path, env=env,
                          text=True, capture_output=True)


@pytest.mark.parametrize('expression,passed', [
    ('Eq ([1;2], [1;2])', True), ('Eq (1,2)', False),
    ('Eq (nan,nan)', False), ('Neq (nan,nan)', True),
    ('Neq (1,2)', True), ('Neq (1,1)', False),
    ('StrictEq (r,r)', True), ('StrictEq (r,ref 1)', False),
    ('StrictNeq (r,ref 1)', True), ('StrictNeq (r,r)', False),
    ('Ok true', True), ('Ok false', False),
    ('Approx (1.,1. +. 1e-8)', True), ('Approx (1.,1. +. 5e-7)', False),
    ('Approx (nan,nan)', True), ('Approx (infinity,infinity)', True),
    ('Approx (infinity,neg_infinity)', False),
    ('Approx (neg_infinity,neg_infinity)', True),
    ('Approx (-0.,0.)', True), ('Approx (nan,1.)', False),
    ('ApproxThreshold (0.,1.,1.)', True),
    ('ApproxThreshold (-1.,1.,1.)', True),
    ('ApproxThreshold (nan,1.,2.)', False),
    ('ApproxThreshold (0.125,1.,1. +. 0.125)', False),
    ('ApproxThreshold (0.125,1.,1. +. 0.0625)', True),
    ('ApproxThreshold (0.125,1.,1. +. 0.25)', False),
    ('ApproxThreshold (0.,-0.,0.)', True),
    ('ApproxThreshold (-1.,nan,nan)', True),
    ('ApproxThreshold (1.,neg_infinity,neg_infinity)', True),
    ('ApproxThreshold (1.,infinity,neg_infinity)', False),
    ('ApproxThreshold (0.1,1.,1.01)', True),
    ('ApproxThreshold (0.1,0.,0.1)', False),
    ('ApproxThreshold (nan,1.,1.)', True),
    ('ApproxThreshold (1.,nan,1.)', False),
    ('ApproxThreshold (1.,infinity,infinity)', True),
    ('ThrowAny (fun () -> failwith "raised")', True),
    ('ThrowAny (fun () -> ())', False), ('Fail ()', False),
    ('FailWith "reason"', False),
])
def test_assertions(dist, tmp_path, expression, passed):
    run = run_case(dist, tmp_path, f'''open Mt
let r = ref 1
let () = from_pair_suites "suite" ["case", fun () -> {expression}]
''')
    assert run.returncode == (0 if passed else 1), run.stderr
    assert run.stdout.startswith('PASS case\n' if passed else 'FAIL case: ')
    assert not run.stderr


def test_mixed_and_unexpected_exception(dist, tmp_path):
    run = run_case(dist, tmp_path, '''open Mt
let () = from_pair_suites "suite" [
 "first", (fun () -> Eq (1,2));
 "crash", (fun () -> failwith "boom");
 "last", (fun () -> Ok true)]
''')
    assert run.returncode == 1
    lines = run.stdout.splitlines()
    assert lines[0] == 'FAIL first: 1 vs 2'
    assert lines[1].startswith('FAIL crash: exception ')
    assert 'boom' in lines[1]
    assert lines[2] == 'PASS last'


@pytest.mark.parametrize('a,b,expected', [
    ('"foo"', '"bar"', '"foo" vs "bar"'),
    ('true', 'false', 'true vs false'),
    ('[|1;2|]', '[|1;3|]', '[1, 2] vs [1, 3]'),
])
def test_value_formatting(dist, tmp_path, a, b, expected):
    run = run_case(dist, tmp_path,
                   f'let () = Mt.from_pair_suites "s" ["value", fun () -> Mt.Eq ({a},{b})]')
    assert run.returncode == 1
    assert run.stdout == f'FAIL value: {expected}\n'


def test_helpers_and_multiple_suites(dist, tmp_path):
    run = run_case(dist, tmp_path, '''let test_id = ref 40
let suites = ref []
let () =
 Mt.eq_suites ~test_id ~suites "eq" 1 1;
 Mt.bool_suites ~test_id ~suites "bool" true;
 Mt.throw_suites ~test_id ~suites "throw" (fun () -> raise Not_found);
 Mt.from_suites "unit" ["unit", fun () -> ()];
 Mt.from_pair_suites "helpers" !suites;
 Mt.from_pair_suites "again" ["last", fun () -> Mt.Ok true]
''')
    assert run.returncode == 0, run.stderr
    assert run.stdout == 'PASS unit\nPASS throw id 43\nPASS bool id 42\nPASS eq id 41\nPASS last\n'
    tree = ast.parse((tmp_path / 'Main.py').read_text())
    assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and isinstance(n.func.value, ast.Name) and n.func.value.id == 'Mt'
               and n.func.attr == 'eq_suites' and len(n.args) == 5 for n in ast.walk(tree))


def test_from_suites_failure_continues(dist, tmp_path):
    run = run_case(dist, tmp_path, '''let () = Mt.from_suites "unit" [
 "first", (fun () -> ()); "crash", (fun () -> raise Not_found);
 "last", (fun () -> ())]
let () = Mt.from_pair_suites "later" ["unreachable", fun () -> Mt.Ok true]
''')
    assert run.returncode == 1
    assert run.stdout.startswith('PASS first\nFAIL crash: exception ')
    assert run.stdout.endswith('PASS last\n')
    assert 'unreachable' not in run.stdout


@pytest.mark.parametrize('source,missing', [
    ('let () = Mt.from_promise_suites "s" []', 'Unbound value Mt.from_promise_suites'),
    ('let x : Mt.promise_suites = []', 'Unbound type constructor Mt.promise_suites'),
])
def test_promise_apis_absent(dist, tmp_path, source, missing):
    compiled = compile_case(dist, tmp_path, source)
    assert compiled.returncode != 0
    assert missing in re.sub(r'\x1b\[[0-9;]*m', '', compiled.stderr)


@pytest.mark.parametrize('sandbox', ['copy', 'symlink', None])
def test_clean_target_only_build(tmp_path, sandbox):
    build = tmp_path / 'build'
    if sandbox == 'copy':
        # Upstream's shared gen_traversal executable can hit ETXTBSY when
        # copied/executed concurrently. Bootstrap the compiler serially; all
        # Stdlib and Mt inputs below still start empty and compile in parallel.
        subprocess.run(['dune', 'build', '-j', '1', '--cache', 'disabled',
                        '--build-dir', str(build), '--sandbox', sandbox,
                        'compiler/bin/melc_main.exe', 'compiler/bin/melppx.exe',
                        '@@compiler/project-libs'], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
    subprocess.run(['dune', 'build', '-j', '8', '--cache', 'disabled', '--build-dir', str(build),
                    *(['--sandbox', sandbox] if sandbox else []),
                    '@tests/mt-py/py', '@stdlib-py/py'], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    dist = build / 'default/tests/mt-py/dist'
    for artifact in ['mt.cmi', 'Mt.py', '.melange-python-cmj/mt.cmj',
                     '__init__.py', 'melange_runtime/__init__.py']:
        assert (dist / artifact).is_file()
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', 'import Mt'], cwd=dist, env=env, check=True)


def test_approx_equality_fallback_reproducer(dist, tmp_path):
    run = run_case(dist, tmp_path, '''let () = Mt.from_pair_suites "repro" [
 "inf", (fun () -> Mt.Approx (infinity, infinity));
 "zero", (fun () -> Mt.ApproxThreshold (0., 1., 1.));
 "negative", (fun () -> Mt.ApproxThreshold (-1., 1., 1.))]
''')
    assert run.returncode == 0, run.stderr
    assert run.stdout == 'PASS inf\nPASS zero\nPASS negative\n'
