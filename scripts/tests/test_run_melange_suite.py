# SPDX-License-Identifier: MIT
"""Small real-compiler programs exercise the runner, never the upstream suite."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / 'scripts/run_melange_suite.py'
spec = importlib.util.spec_from_file_location('suite_runner', RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


@pytest.fixture(scope='module', autouse=True)
def prerequisites():
    subprocess.run(['dune', 'build', 'compiler/bin/melc_main.exe',
                    'compiler/bin/melppx.exe', '@stdlib-py/py', '@belt-py/py',
                    '@tests/mt-py/py'], cwd=ROOT, check=True)


def run_suite(tmp_path, sources, *, jobs=1, timeout=3, extra=(), env=None):
    entries = []
    for name, (source, status) in sources.items():
        path = tmp_path / name
        path.write_text(source)
        if name.endswith('.ml'):
            entries.append(f'[[files]]\npath = {json.dumps(str(path))}\nstatus = "{status}"\n')
    manifest = tmp_path / 'classification.toml'
    manifest.write_text('\n'.join(entries))
    output = tmp_path / 'results.json'
    proc = subprocess.run([sys.executable, str(RUNNER), '--classification', str(manifest),
                           '--output', str(output), '--skip-prereq-build', '--jobs', str(jobs),
                           '--timeout', str(timeout), *extra], cwd=tmp_path, env=env,
                          text=True, capture_output=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(output.read_text())
    assert report['applicable'] == len(report['results']) == sum(report['counts'].values())
    assert [r['path'] for r in report['results']] == sorted(r['path'] for r in report['results'])
    return report


PROGRAMS = {
    'z_pass.ml': ('let () = Mt.from_pair_suites "s" ["ok", fun () -> Mt.Eq (42,42)]', 'applicable'),
    'a_bad.ml': ('let x : int = "wrong"', 'applicable'),
    'failed.ml': ('let () = Mt.from_pair_suites "s" ["bad", fun () -> Mt.Ok false]', 'applicable'),
    'crash.ml': ('let () = failwith "boom"', 'applicable'),
    'helper.ml': ('let answer = Leaf.answer + 1', 'support'),
    'helper.mli': ('val answer : int', 'support'),
    'leaf.ml': ('let answer = 41', 'support'),
    'local.ml': ('let () = Mt.from_pair_suites "s" ["local", fun () -> Mt.Eq (Helper.answer,42)]', 'applicable'),
}


def test_real_programs_and_parallel_determinism(tmp_path):
    reports = [run_suite(tmp_path, PROGRAMS, jobs=jobs) for jobs in (1, 2)]
    for report in reports:
        statuses = {Path(r['path']).name: r['status'] for r in report['results']}
        assert statuses == {'z_pass.ml': 'pass', 'a_bad.ml': 'compile_error',
                            'failed.ml': 'execution_error', 'crash.ml': 'execution_error', 'local.ml': 'pass'}
        assert report['counts'] == {'pass': 2, 'compile_error': 1, 'execution_error': 2, 'timeout': 0}
        assert report['pass_rate_pct'] == 40
        local = next(r for r in report['results'] if r['path'].endswith('/local.ml'))
        assert {Path(p).name for p in local['deps']} == {'helper.ml', 'leaf.ml'}
        for result in report['results']:
            assert bool(result['first_error']) == (result['status'] != 'pass')
            assert result['duration_ms'] >= 0
    def stable(report):
        return [{k: v for k, v in r.items() if k != 'duration_ms'} for r in report['results']]
    assert stable(reports[0]) == stable(reports[1])


def test_clean_environment_and_filter(tmp_path):
    # ocamldep is the only discovery tool needed after prerequisites. No melc,
    # melppx or Python executable is on this minimal PATH.
    bindir = tmp_path / 'bin'
    bindir.mkdir()
    import shutil
    (bindir / 'ocamldep').symlink_to(shutil.which('ocamldep'))
    env = dict(os.environ, PATH=str(bindir))
    env.pop('PYTHONPATH', None)
    report = run_suite(tmp_path, PROGRAMS, env=env, extra=('--only', 'z_pass.ml'))
    assert report['applicable'] == report['counts']['pass'] == 1


def test_program_timeout(tmp_path):
    started = time.monotonic()
    report = run_suite(tmp_path, {'hang.ml': ('let () = while true do () done', 'applicable')}, timeout=0.5)
    result, = report['results']
    assert result['status'] == 'timeout'
    assert result['phase'] == 'execute'
    assert time.monotonic() - started < 5


def test_timeout_kills_descendants(tmp_path):
    pidfile = tmp_path / 'child.pid'
    script = ('import subprocess,sys,time\n'
              'p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"])\n'
              f'open({str(pidfile)!r},"w").write(str(p.pid))\n'
              'time.sleep(60)\n')
    with pytest.raises(runner.CommandFailure) as caught:
        runner.command([sys.executable, '-c', script], cwd=tmp_path, env=os.environ, timeout=0.5)
    assert caught.value.timed_out
    pid = int(pidfile.read_text())
    # A killed descendant can briefly remain a zombie until init reaps it.
    stat = Path(f'/proc/{pid}/stat')
    wait_for_cleanup(stat)


def wait_for_cleanup(stat):
    deadline = time.monotonic() + 2
    while True:
        # Read once per poll; reaping between exists() and read_text() races.
        try:
            state = stat.read_text().split()[2]
        except OSError:
            return
        if state == 'Z':
            return
        assert time.monotonic() < deadline, 'descendant is still running'
        time.sleep(0.01)


@pytest.mark.parametrize('error', [FileNotFoundError, ProcessLookupError, OSError])
def test_cleanup_poll_tolerates_reaping(error):
    class ReapedProcess:
        reads = 0

        def read_text(self):
            self.reads += 1
            if self.reads == 1:
                return '123 (python) R'
            raise error('process reaped during polling')

    stat = ReapedProcess()
    wait_for_cleanup(stat)
    assert stat.reads == 2


def test_fatal_stderr_wins_over_ordinary_stdout(tmp_path):
    report = run_suite(tmp_path, {
        'crash.ml': ('let () = print_endline "starting"; failwith "probe"', 'applicable'),
    })
    result, = report['results']
    assert result['status'] == 'execution_error'
    assert result['stdout'] == 'starting\n'
    assert result['first_error'].startswith('Fatal error: exception Failure')
    assert 'probe' in result['first_error']
    assert result['first_error'] in result['stderr']
    # Empty stderr still selects the Mt failure over ordinary suite output.
    assert runner.first_error('PASS first\nFAIL case: probe\nPASS last\n', '') == 'FAIL case: probe'


def test_missing_python_is_execution_error(tmp_path):
    missing = tmp_path / 'missing-python'
    report = run_suite(tmp_path, {'main.ml': ('let answer = 42', 'applicable')},
                       extra=('--python', str(missing)))
    result, = report['results']
    assert result['phase'] == 'execute'
    assert result['status'] == 'execution_error'
    assert result['exit_code'] is None
    assert str(missing) in result['first_error']
    assert report['counts'] == {'pass': 0, 'compile_error': 0, 'execution_error': 1, 'timeout': 0}


def test_compile_timeout_and_output_excerpt(tmp_path):
    with pytest.raises(runner.CommandFailure) as caught:
        runner.command([sys.executable, '-c', 'print("x"*20000); raise SystemExit(3)'],
                       cwd=tmp_path, env=os.environ, timeout=2)
    assert caught.value.code == 3
    assert len(caught.value.stdout) < 8300
    assert '[truncated]' in caught.value.stdout


def test_compile_timeout_records_phase(tmp_path, monkeypatch):
    from argparse import Namespace
    source = tmp_path / 'main.ml'
    source.write_text('let x = 1')
    entry = {'path': str(source), 'status': 'applicable'}
    def timeout(*a, **kw):
        raise runner.CommandFailure(-9, '', '', timed_out=True)
    monkeypatch.setattr(runner, 'command', timeout)
    result = runner.run_one(entry, {str(source): entry},
                            Namespace(timeout=0.1, python=sys.executable), tmp_path)
    assert result['status'] == 'timeout'
    assert result['phase'] == 'compile'


def test_root_interface_and_mt_global_replacement(tmp_path):
    report = run_suite(tmp_path, {
        'main.ml': ('let suites = ref []\nlet id = ref 0\nlet () = Mt_global.collect_eq id suites "eq" Helper.answer 42; Mt.from_pair_suites "s" !suites', 'applicable'),
        'main.mli': ('val id : int ref\nval suites : Mt.pair_suites ref', 'support'),
        'helper.ml': ('let answer = 42', 'support'),
        'mt_global.ml': ('this upstream JS harness must never compile', 'support'),
    })
    assert report['results'][0]['status'] == 'pass', report['results'][0]
