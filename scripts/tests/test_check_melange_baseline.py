# SPDX-License-Identifier: MIT
"""Regression detection, input validation, additive updates and Make integration."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

HEADER = '# SPDX-License-Identifier: MIT\n'

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/check_melange_baseline.py'
COMPILED = ROOT / 'dogfood/check_melange_baseline/check_melange_baseline.py'
spec = importlib.util.spec_from_file_location('baseline', SCRIPT)
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)


@pytest.fixture(scope='module', autouse=True)
def build_compiled_checker():
    subprocess.run(['dune', 'build', '@dogfood/check_melange_baseline/py'], cwd=ROOT, check=True)


def run_pair(reference, compiled, *, cwd=None, outputs=(), install_compiled=None,
             env=None, exception_line=None):
    """Compare outputs at the same paths and allow traceback frames to differ."""
    def snapshot():
        return [path.read_bytes() if path.exists() else None for path in outputs]

    before = snapshot()
    expected = subprocess.run(reference, cwd=cwd, env=env, capture_output=True)
    expected_files = snapshot()
    for path, old, current in zip(outputs, before, expected_files, strict=True):
        if old != current:
            if old is None:
                path.unlink()
            else:
                path.write_bytes(old)
    if install_compiled is not None:
        install_compiled()
    run = subprocess.run(compiled, cwd=cwd, env=env, capture_output=True)
    assert (run.returncode, run.stdout) == (expected.returncode, expected.stdout)
    if exception_line is None:
        assert run.stderr == expected.stderr
        assert b'Traceback' not in run.stderr
    else:
        for result in (expected, run):
            assert result.stderr.startswith(b'Traceback (most recent call last):')
            assert result.stderr.splitlines()[-1] == exception_line
        assert b'CamlError' not in run.stderr
        assert b'During handling of the above exception' not in run.stderr
    assert snapshot() == expected_files
    return subprocess.CompletedProcess(run.args, run.returncode,
                                       run.stdout.decode(), run.stderr.decode())


def run_checker(*args, baseline_path=None, env=None, exception_line=None):
    return run_pair([sys.executable, str(SCRIPT), *args],
                    [sys.executable, str(COMPILED), *args],
                    outputs=() if baseline_path is None else (baseline_path,),
                    env=env, exception_line=exception_line)


def run_make_checker(tmp_path, command):
    live = tmp_path / 'scripts/check_melange_baseline.py'
    shutil.copyfile(SCRIPT, live)

    def install_compiled():
        live.write_text(
            'import sys\nfrom pathlib import Path\n'
            f'sys.path.insert(0, {str(COMPILED.parent)!r})\n'
            'from check_melange_baseline import run\n'
            'sys.exit(run(Path(__file__).resolve().parents[1]))\n')

    return run_pair(command, command, cwd=tmp_path,
                    outputs=(tmp_path / 'tests/melange-suite/baseline.txt',
                             tmp_path / '_build/melange-suite/results.json',
                             tmp_path / 'runner-called'),
                    install_compiled=install_compiled)


@pytest.fixture
def inputs(tmp_path):
    paths = [f'tests/{name}.ml' for name in ('a', 'b', 'c')]
    manifest = {'files': [dict(path=p, status='applicable') for p in paths]}
    results = {'results': [dict(path=p, status='pass', first_error='') for p in paths]}
    (tmp_path / 'baseline.txt').write_text(HEADER + paths[0] + '\n' + paths[1] + '\n')
    return paths, results, manifest


def invoke(tmp_path, inputs, *args):
    paths, results, manifest = inputs
    (tmp_path / 'results.json').write_text(json.dumps(results))
    (tmp_path / 'classification.toml').write_text('\n'.join(
        '[[files]]\n' + '\n'.join(f'{k} = {json.dumps(v)}' for k, v in e.items())
        for e in manifest['files']))
    return run_checker('--baseline', str(tmp_path / 'baseline.txt'),
        '--results', str(tmp_path / 'results.json'), '--classification', str(tmp_path / 'classification.toml'),
        *args, baseline_path=tmp_path / 'baseline.txt')


@pytest.mark.parametrize('status', ['pass', 'compile_error', 'execution_error', 'timeout', 'missing'])
@pytest.mark.parametrize('update', [False, True])
def test_preserves_every_old_entry_and_reports_new_pass(tmp_path, inputs, status, update):
    paths, results, _ = inputs
    results['results'][0].update(status=status, first_error='deliberate failure')
    if status == 'missing':
        results['results'].pop(0)
    # Cached pass rate must never mask a baseline failure.
    results.update(pass_rate_pct=99.99, counts={'pass': 10000})
    original = (tmp_path / 'baseline.txt').read_bytes()
    run = invoke(tmp_path, inputs, *(['--update'] if update else []))
    assert run.returncode == (0 if status == 'pass' else 1), run.stderr
    assert f'NEW PASS {paths[2]}' in run.stdout
    if status != 'pass':
        assert f'REGRESSION {paths[0]}: {status}:' in run.stdout
        assert ('no diagnostic recorded' if status == 'missing' else 'deliberate failure') in run.stdout
    expected = (HEADER + ''.join(p + '\n' for p in paths)).encode() if update else original
    assert (tmp_path / 'baseline.txt').read_bytes() == expected
    # A second update is deterministic and continues to retain regressions.
    if update:
        again = invoke(tmp_path, inputs, '--update')
        assert again.returncode == run.returncode
        assert '0 newly passing' in again.stdout
        assert (tmp_path / 'baseline.txt').read_bytes() == expected


@pytest.mark.parametrize('content, error', [
    (b'tests/b.ml\ntests/a.ml\n', 'sorted'),
    (b'tests/a.ml\ntests/a.ml\n', 'duplicate'),
    (b'tests/a.ml \n', 'invalid baseline'), (b'\n', 'invalid baseline'),
    (b'/tests/a.ml\n', 'invalid baseline'), (b'../tests/a.ml\n', 'invalid baseline'),
    (b'./tests/a.ml\n', 'invalid baseline'), (b'tests//a.ml\n', 'invalid baseline'),
    (b'tests/a.py\n', 'invalid baseline'), (b'tests\\a.ml\n', 'invalid baseline'),
    (b'tests/a.ml\r\n', 'LF'), (b'tests/a.ml', 'newline'),
    (b'\xff\n', 'utf-8'), (b'tests/unknown.ml\n', 'non-applicable')])
@pytest.mark.parametrize('update', [False, True])
def test_invalid_baseline_never_rewritten(tmp_path, inputs, content, error, update):
    content = HEADER.encode() + content
    (tmp_path / 'baseline.txt').write_bytes(content)
    run = invoke(tmp_path, inputs, *(['--update'] if update else []))
    assert run.returncode == 2
    assert error in run.stderr
    assert (tmp_path / 'baseline.txt').read_bytes() == content


@pytest.mark.parametrize('status', ['skip', 'support'])
def test_reclassification_requires_explicit_review(tmp_path, inputs, status):
    inputs[2]['files'][0]['status'] = status
    original = (tmp_path / 'baseline.txt').read_bytes()
    run = invoke(tmp_path, inputs, '--update')
    assert run.returncode == 2 and 'non-applicable baseline' in run.stderr
    assert (tmp_path / 'baseline.txt').read_bytes() == original


@pytest.mark.parametrize('mutation, message', [
    ('duplicate_result', 'duplicate results'), ('duplicate_classification', 'duplicate classification'),
    ('invalid_status', 'invalid results status'), ('invalid_path', 'invalid results entry'),
    ('extra', 'non-applicable results'), ('bad_error', 'invalid first_error'),
    ('bad_list', 'results must be a list')])
def test_invalid_results_fail_cleanly(tmp_path, inputs, mutation, message):
    paths, results, classification = inputs
    if mutation == 'duplicate_result':
        results['results'].append(results['results'][0])
    elif mutation == 'duplicate_classification':
        classification['files'].append(classification['files'][0])
    elif mutation == 'invalid_status':
        results['results'][0]['status'] = 'unknown'
    elif mutation == 'invalid_path':
        results['results'][0]['path'] = '../a.ml'
    elif mutation == 'extra':
        results['results'].append(dict(path='extra.ml', status='pass'))
    elif mutation == 'bad_error':
        results['results'][0]['first_error'] = None
    else:
        results['results'] = {}
    original = (tmp_path / 'baseline.txt').read_bytes()
    run = invoke(tmp_path, inputs, '--update')
    assert run.returncode == 2 and message in run.stderr
    assert (tmp_path / 'baseline.txt').read_bytes() == original


def test_empty_baseline_can_be_initialized(tmp_path, inputs):
    (tmp_path / 'baseline.txt').write_text(HEADER)
    assert invoke(tmp_path, inputs, '--update').returncode == 0
    assert (tmp_path / 'baseline.txt').read_text().splitlines() == [HEADER.rstrip('\n'), *inputs[0]]


def test_missing_inputs_are_actionable(tmp_path, inputs):
    invoke(tmp_path, inputs)
    (tmp_path / 'results.json').unlink()
    run = run_checker('--results', str(tmp_path / 'results.json'))
    assert run.returncode == 2 and 'Melange baseline:' in run.stderr
    assert 'Traceback' not in run.stderr


@pytest.mark.parametrize('existing', [False, True])
def test_make_update_baseline_reuses_results_or_runs_suite(tmp_path, existing):
    shutil.copy(ROOT / 'Makefile', tmp_path)
    (tmp_path / 'scripts').mkdir()
    (tmp_path / 'tests/melange-suite').mkdir(parents=True)
    (tmp_path / '_build/melange-suite').mkdir(parents=True)
    (tmp_path / 'tests/melange-suite/baseline.txt').write_text(HEADER + 'tests/a.ml\n')
    (tmp_path / 'tests/melange-suite/classification.toml').write_text(
        '[[files]]\npath="tests/a.ml"\nstatus="applicable"\n'
        '[[files]]\npath="tests/b.ml"\nstatus="applicable"\n')
    results = json.dumps({'results': [dict(path=f'tests/{n}.ml', status='pass') for n in ('b', 'a')]})
    result_path = tmp_path / '_build/melange-suite/results.json'
    (tmp_path / 'scripts/run_melange_suite.py').write_text(
        'from pathlib import Path\nimport sys\nassert sys.argv[1:] == []\n'
        f'Path("_build/melange-suite/results.json").write_text({results!r})\n'
        'Path("runner-called").touch()\n')
    if existing:
        result_path.write_text(results)
    for _ in range(2):
        run = run_make_checker(tmp_path, ['make', 'update-baseline', f'PYTHON={sys.executable}'])
        assert run.returncode == 0, run.stdout + run.stderr
        assert (tmp_path / 'tests/melange-suite/baseline.txt').read_bytes() == (HEADER + 'tests/a.ml\ntests/b.ml\n').encode()
    assert (tmp_path / 'runner-called').exists() == (not existing)


@pytest.mark.parametrize('content', [
    b'', b'tests/a.ml\n', b'# SPDX-License-Identifier: Apache-2.0\ntests/a.ml\n',
    b'# SPDX-License-Identifier: MIT \ntests/a.ml\n',
    b' # SPDX-License-Identifier: MIT\ntests/a.ml\n',
    b'\n# SPDX-License-Identifier: MIT\ntests/a.ml\n',
    HEADER.encode() + b'# stray comment\ntests/a.ml\n',
    HEADER.encode() + b'tests/a.ml\n\n',
    HEADER.encode() + HEADER.encode() + b'tests/a.ml\n'])
@pytest.mark.parametrize('update', [False, True])
def test_strict_header_and_no_comments_or_blank_lines(tmp_path, inputs, content, update):
    path = tmp_path / 'baseline.txt'
    path.write_bytes(content)
    run = invoke(tmp_path, inputs, *(['--update'] if update else []))
    assert run.returncode == 2
    assert 'Melange baseline:' in run.stderr and 'Traceback' not in run.stderr
    assert path.read_bytes() == content


def test_header_only_update_remains_header_only_without_new_passes(tmp_path, inputs):
    path = tmp_path / 'baseline.txt'
    path.write_text(HEADER)
    for row in inputs[1]['results']:
        row['status'] = 'compile_error'
    assert invoke(tmp_path, inputs, '--update').returncode == 0
    assert path.read_bytes() == HEADER.encode()


@pytest.mark.parametrize('grow', [False, True])
def test_make_update_committed_baseline_zero_diff(tmp_path, grow):
    shutil.copy(ROOT / 'Makefile', tmp_path)
    (tmp_path / 'scripts').mkdir()
    (tmp_path / 'tests/melange-suite').mkdir(parents=True)
    (tmp_path / '_build/melange-suite').mkdir(parents=True)
    for name in ('baseline.txt', 'classification.toml'):
        shutil.copy(ROOT / 'tests/melange-suite' / name, tmp_path / 'tests/melange-suite' / name)
    path = tmp_path / 'tests/melange-suite/baseline.txt'
    original = path.read_bytes()
    lines = original.decode().splitlines()
    assert lines[0] + '\n' == HEADER
    paths = lines[1:]
    assert paths
    count = len(paths)
    (tmp_path / '_build/melange-suite/results.json').write_text(json.dumps({
        'results': [dict(path=p, status='pass') for p in lines[1:]]}))
    if grow:
        # A new applicable pass grows today's baseline to 240 paths. Keep the
        # assertions relative so future legitimate baseline updates stay valid.
        new = 'tests/nat830_new_pass.ml'
        assert new not in paths
        manifest = tmp_path / 'tests/melange-suite/classification.toml'
        with manifest.open('a') as stream:
            stream.write(f'\n[[files]]\npath = "{new}"\nstatus = "applicable"\n')
        result_path = tmp_path / '_build/melange-suite/results.json'
        results = json.loads(result_path.read_text())
        results['results'].append(dict(path=new, status='pass'))
        result_path.write_text(json.dumps(results))
        run = run_make_checker(tmp_path, ['make', 'update-baseline', f'PYTHON={sys.executable}'])
        assert run.returncode == 0, run.stdout + run.stderr
        assert '1 newly passing' in run.stdout
        expected_paths = sorted([*paths, new])
        assert path.read_text().splitlines() == [HEADER.rstrip('\n'), *expected_paths]
        original = path.read_bytes()
        count = len(original.decode().splitlines()[1:])
        assert count == len(expected_paths) == len(paths) + 1
    # Check and repeated Make updates must accept the actual current count.
    for command in ([sys.executable, str(tmp_path / 'scripts/check_melange_baseline.py')],
                    ['make', 'update-baseline', f'PYTHON={sys.executable}'],
                    ['make', 'update-baseline', f'PYTHON={sys.executable}']):
        run = run_make_checker(tmp_path, command)
        assert run.returncode == 0, run.stdout + run.stderr
        assert f'{count} files, 0 regressions, 0 newly passing' in run.stdout
        assert path.read_bytes() == original


def test_check_real_repo_inputs(tmp_path):
    baseline_path = ROOT / 'tests/melange-suite/baseline.txt'
    paths = baseline_path.read_text(encoding='utf-8').splitlines()[1:]
    results = tmp_path / 'results.json'
    results.write_text(json.dumps({'results': [dict(path=p, status='pass') for p in paths]}))
    run = run_checker('--results', str(results))
    assert run.returncode == 0
    assert run.stdout == f'Melange baseline: {len(paths)} files, 0 regressions, 0 newly passing\n'


@pytest.mark.parametrize('key, value, diagnostic', [
    ('path', 'tests/a\u00a0.ml', 'invalid results entry'),
    ('path', 'tests/\ud800.ml', 'non-applicable results'),
    ('status', '\ud800', 'invalid results status'),
])
def test_foreign_strings(tmp_path, inputs, key, value, diagnostic):
    inputs[1]['results'][0][key] = value
    run = invoke(tmp_path, inputs, '--update')
    assert run.returncode == 2 and diagnostic in run.stderr


@pytest.mark.parametrize('update', [False, True])
def test_uncaught_unicode_encoding_error(tmp_path, update):
    baseline_path = tmp_path / 'baseline.txt'
    classification = tmp_path / 'classification.toml'
    results = tmp_path / 'results.json'
    original = (HEADER + 'a.ml\n').encode()
    baseline_path.write_bytes(original)
    files = '[[files]]\npath="a.ml"\nstatus="applicable"\n'
    rows = [dict(path='a.ml', status='timeout', first_error='\ud800')]
    if update:
        files += '\n[[files]]\npath="b.ml"\nstatus="applicable"\n'
        rows.append(dict(path='b.ml', status='pass'))
    classification.write_text(files)
    results.write_text(json.dumps({'results': rows}))

    run = run_checker('--baseline', str(baseline_path), '--classification',
                      str(classification), '--results', str(results),
                      *(['--update'] if update else []), baseline_path=baseline_path,
                      env=dict(os.environ, PYTHONIOENCODING='utf-8:strict'),
                      exception_line=(
                          b"UnicodeEncodeError: 'utf-8' codec can't encode character "
                          b"'\\ud800' in position 26: surrogates not allowed"))
    assert run.returncode == 1
    if update:
        assert run.stdout == ('Updated baseline: 2 files; retained all 1 existing entries\n'
                              'Melange baseline: 1 files, 1 regressions, 1 newly passing\n')
        assert baseline_path.read_bytes() == original + b'b.ml\n'
    else:
        assert run.stdout == 'Melange baseline: 1 files, 1 regressions, 0 newly passing\n'
        assert baseline_path.read_bytes() == original


@pytest.mark.parametrize('content, diagnostic', [
    ('{', 'Expecting property name'),
    ('{}', "'results'"),
    ('null', "'NoneType' object is not subscriptable"),
])
def test_results_load_errors(tmp_path, content, diagnostic):
    results = tmp_path / 'results.json'
    results.write_text(content)
    run = run_checker('--results', str(results))
    assert run.returncode == 2 and diagnostic in run.stderr


@pytest.mark.parametrize('args, code', [(['--help'], 0), (['--unknown'], 2), (['--baseline'], 2)])
def test_argparse_parity(args, code):
    assert run_checker(*args).returncode == code
