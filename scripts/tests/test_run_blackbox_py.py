# SPDX-License-Identifier: MIT
"""Real warm-cache execution and failure-report regressions in an isolated suite."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def test_fresh_collections_and_failure_reports(tmp_path):
    subprocess.run(['dune', 'build', 'compiler/bin/melc_main.exe', 'compiler/bin/melppx.exe',
                    '@stdlib-py/py', '@belt-py/py'], cwd=ROOT, check=True, capture_output=True)
    project = tmp_path / 'project'
    project.mkdir()
    (project / 'dune-project').write_text('(lang dune 3.21)\n(cram enable)\n')
    shutil.copytree(ROOT / 'tests/blackbox-py', project / 'tests/blackbox-py')
    scripts = project / 'scripts'
    scripts.mkdir()
    for name in ('run_blackbox_py.py', 'suite_report.py'):
        shutil.copyfile(ROOT / 'scripts' / name, scripts / name)
    inventory = json.loads((project / 'tests/blackbox-py/manifest.json').read_text())['tests']
    for entry in inventory:
        if entry['upstream']:
            source = project / entry['upstream']
            source.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / entry['upstream'], source)
    binary = project / 'compiler/bin'
    binary.mkdir(parents=True)
    for name in ('melc_main.exe', 'melppx.exe'):
        shutil.copy2(ROOT / '_build/default/compiler/bin' / name, binary / name)
    for lib in ('stdlib-py', 'belt-py'):
        shutil.copytree(ROOT / '_build/default' / lib / 'dist', project / lib / 'dist',
                        ignore=shutil.ignore_patterns('melange_runtime'))
        (project / lib / 'dune').write_text('(alias (name py))\n')
    shutil.copytree(ROOT / 'runtime/python/melange_runtime', project / 'runtime/python/melange_runtime')
    counter = tmp_path / 'counter'
    setup = project / 'tests/blackbox-py/setup.sh'
    # This temporary probe lives only in the isolated fixture, never in the checkout.
    with setup.open('a') as stream:
        stream.write('\nprintf "executed\\n" >> "' + str(counter) + '"\n')
    output = tmp_path / 'blackbox.json'
    command = [sys.executable, str(scripts / 'run_blackbox_py.py'), '--output', str(output)]
    def collect(extra=()):
        done = subprocess.run(command + list(extra), cwd=project, capture_output=True, text=True)
        rows = json.loads(output.read_text())['results']
        return done, rows
    for iteration in (1, 2):
        done, rows = collect(['--python', sys.executable])
        assert done.returncode == 0, done.stdout + done.stderr + str(rows)
        assert len(rows) == 18 and all(r['status'] == 'pass' for r in rows)
        assert len(counter.read_text().splitlines()) == iteration * 18
    done, rows = collect(['--python', '/usr/bin/false'])
    assert done.returncode != 0
    assert len(rows) == 18 and all(r['status'] == 'fail' for r in rows)
    broken = project / 'tests/blackbox-py/intoverflow.t'
    broken.write_text(broken.read_text().replace('  2147483647\n', '  WRONG EXPECTATION\n', 1))
    done, rows = collect(['--python', sys.executable])
    assert done.returncode != 0
    assert sum(r['status'] == 'pass' for r in rows) == 17
    assert sum(r['status'] == 'fail' for r in rows) == 1
    # Publish the failed collection with the real report CLI despite collector failure.
    fixture_results = tmp_path / 'suite.json'
    fixture_results.write_text('{"results": []}')
    classification = tmp_path / 'classification.toml'
    classification.write_text('files = []\n')
    dashboard, summary = tmp_path / 'dashboard.md', tmp_path / 'summary.md'
    subprocess.run([sys.executable, str(scripts / 'suite_report.py'), '--results', str(fixture_results),
                    '--classification', str(classification), '--blackbox-results', str(output),
                    '--output', str(dashboard), '--github-step-summary'],
                   env=dict(os.environ, GITHUB_STEP_SUMMARY=str(summary)), check=True, capture_output=True)
    for path in (dashboard, summary):
        assert 'Total: 18; pass: 17; fail: 1.' in path.read_text()
        assert 'intoverflow.t' in path.read_text()

    broken.write_text((ROOT / 'tests/blackbox-py/intoverflow.t').read_text())
    opaque = project / 'tests/blackbox-py/opaque.t'
    opaque.write_text(opaque.read_text().replace(
        'for _round = 1 to 10 do total := !total + Sys.opaque_identity (pure 2) done', '()'))
    done, rows = collect(['--python', sys.executable])
    assert done.returncode != 0
    assert [r['path'] for r in rows if r['status'] == 'fail'] == ['tests/blackbox-py/opaque.t']
