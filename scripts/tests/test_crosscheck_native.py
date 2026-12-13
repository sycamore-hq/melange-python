# SPDX-License-Identifier: MIT
"""Native crosscheck contracts, including real disposable OCaml programs."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('crosscheck', ROOT / 'scripts/crosscheck-native.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


@pytest.mark.parametrize('entry', [
    'hello', 'hello || reason', 'hello | reason | extra', '| reason',
    'hello |', 'hello |   ', 'hello | reason\nhello | duplicate',
    'missing | stale',
])
def test_invalid_manifest(tmp_path, entry):
    manifest = tmp_path / 'exclusions'
    manifest.write_text(entry)
    with pytest.raises(ValueError):
        check.exclusions(manifest, [Path('hello')])


def test_valid_manifest(tmp_path):
    manifest = tmp_path / 'exclusions'
    manifest.write_text('# comment\n\n hello | documented difference \n')
    assert check.exclusions(manifest, [Path('hello')]) == {'hello': 'documented difference'}


@pytest.fixture
def native(tmp_path):
    if not shutil.which('ocamlopt') and not shutil.which('ocamlc'):
        pytest.fail('native crosscheck tests require the pinned OCaml switch')
    cases = tmp_path / 'cases'
    cases.mkdir()
    # Keep the production minimum in effect even for CLI contract tests.
    for i in range(20):
        case = cases / f'case_{i:02}'
        case.mkdir()
        (case / 'main.ml').write_text('let () = print_endline "hello"\n')
        (case / 'expected.stdout').write_bytes(b'hello\n')
    manifest = tmp_path / 'exclusions'
    manifest.write_text('')

    def run(*extra):
        env = dict(os.environ, TMPDIR=str(tmp_path), OCAMLRUNPARAM='b=1',
                   OCAMLPARAM='invalid inherited state')
        result = subprocess.run(
            [str(ROOT / 'scripts/crosscheck-native.sh'), '--cases', str(cases),
             '--exclusions', str(manifest), *extra],
            capture_output=True, text=True, env=env, cwd=tmp_path,
        )
        assert not list(tmp_path.glob('melpy-native.*'))
        assert not list(cases.rglob('*.cmi'))
        return result
    return cases / 'case_00', manifest, run


def test_success(native):
    _, _, run = native
    result = run()
    assert result.returncode == 0, result.stderr
    assert 'total=20, passed=20, excluded=0, failed=0' in result.stdout


@pytest.mark.parametrize('file,value,diagnostic', [
    ('expected.stdout', b'hello', 'stdout differs'),
    ('expected.stdout', b'hello\r\n', 'stdout differs'),
    ('expected.stdout', b'\xff\n', 'stdout differs'),
    ('expected.stderr', b'wrong\n', 'stderr differs'),
    ('expected.exit', b'7\n', 'exit status: expected 7, actual 0'),
    ('expected.stderr.contains', b'absent', 'missing required substring'),
])
def test_mismatch_fails(native, file, value, diagnostic):
    case, _, run = native
    (case / file).write_bytes(value)
    result = run()
    assert result.returncode == 1
    assert diagnostic in result.stderr


def test_nonzero_exit_and_stderr(native):
    case, _, run = native
    (case / 'main.ml').write_text('let () = prerr_endline "diagnostic"; exit 7\n')
    (case / 'expected.stdout').unlink()
    (case / 'expected.exit').write_text('7')
    (case / 'expected.stderr.contains').write_text('diagnostic')
    assert run().returncode == 0
    (case / 'expected.stderr').write_text('diagnostic\n')
    assert run().returncode == 0


def test_compile_failure_is_not_expected_runtime_exit(native):
    case, _, run = native
    (case / 'main.ml').write_text('invalid syntax !')
    (case / 'expected.exit').write_text('2')
    result = run()
    assert result.returncode == 1
    assert 'compilation failed' in result.stderr


def test_audit_detects_unnecessary_exclusion(native):
    case, manifest, run = native
    manifest.write_text('case_00 | alleged width difference\n')
    assert run().returncode == 0
    result = run('--audit-excluded')
    assert result.returncode == 1
    assert 'excluded case matches native' in result.stderr
    (case / 'expected.stdout').write_text('different\n')
    result = run('--audit-excluded')
    assert result.returncode == 0, result.stderr
    assert 'audited=1' in result.stdout
    (case / 'main.ml').write_text('invalid syntax !')
    assert run('--audit-excluded').returncode == 1


def test_minimum_and_discovery(native):
    case, _, run = native
    hidden = case.parent / '_ignored'
    hidden.mkdir()
    (case.parent / '.ignored').mkdir()
    assert len(check.discover(case.parent)) == 20
    shutil.rmtree(case)
    result = run()
    assert result.returncode == 1
    assert 'require >= 20' in result.stderr
