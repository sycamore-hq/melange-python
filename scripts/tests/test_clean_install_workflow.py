# SPDX-License-Identifier: MIT
"""Guard the clean CI recipe and exercise archive-only runtime installation."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = Path(__file__).resolve().parents[2]


def opam_environment():
    env = dict(os.environ, OPAMCOLOR='always', CLICOLOR_FORCE='1')
    # Local switches are discovered relative to ROOT, before moving outside it.
    # switch show returns the project directory, not its _opam install prefix.
    if not env.get('OPAMSWITCH'):
        env['OPAMSWITCH'] = subprocess.run(
            ['opam', 'switch', 'show', '--color=never'], cwd=ROOT, env=env,
            check=True, text=True, capture_output=True).stdout.strip()
        assert env['OPAMSWITCH'] and '\x1b' not in env['OPAMSWITCH']
    return env


def test_clean_install_workflow():
    workflow = yaml.safe_load((ROOT / '.github/workflows/clean-install.yml').read_text())
    # PyYAML's YAML 1.1 loader treats the Actions key `on` as boolean True.
    triggers = workflow.get('on', workflow.get(True))
    assert {'pull_request', 'push', 'workflow_dispatch'} <= triggers.keys()
    assert triggers['push'] == {'branches': ['main'], 'tags': ['v*']}
    job = workflow['jobs']['clean-install']
    assert job['runs-on'] == 'ubuntu-latest'
    assert job['env']['TMPDIR'] == '${{ github.workspace }}/../opam-tmp'
    steps = job['steps']
    actions = {step['uses']: step.get('with', {}) for step in steps if 'uses' in step}
    assert actions['actions/checkout@v4'] == {'path': 'checkout', 'persist-credentials': False}
    assert actions['actions/setup-python@v5']['python-version'] == '3.12'
    assert actions['ocaml/setup-ocaml@v3']['ocaml-compiler'] == '5.3.0'
    assert actions['ocaml/setup-ocaml@v3']['cache'] is False
    assert actions['ocaml/setup-ocaml@v3']['opam-pin'] is False
    runs = '\n'.join(step.get('run', '') for step in steps)
    ordered = [
        'opam switch create clean-install ocaml-base-compiler.5.3.0 --yes',
        'echo "OPAMSWITCH=clean-install" >> "$GITHUB_ENV"',
        'TEST_SHA="$(git -C checkout rev-parse HEAD)"',
        'cp -R checkout/templates/basic',
        '-m build --outdir "$RUNNER_TEMP/runtime-dist" checkout/runtime/python',
        'opam pin add --yes --no-action melange-python "git+file://${GITHUB_WORKSPACE}/checkout#${TEST_SHA}"',
        'opam install --yes melange-python',
        'rm -rf "${GITHUB_WORKSPACE}/checkout"',
        '[ ! -e "${GITHUB_WORKSPACE}/checkout" ]',
        'python3 -m venv "$RUNNER_TEMP/runtime-venv"',
        '-m pip install --no-index --no-deps "$RUNNER_TEMP"/runtime-dist/*.whl',
        'VERSION="$(opam var --color=never melange-python:version)"',
        '[[ -n "$VERSION" && "$VERSION" != "--" ]]',
        'export VERSION',
        'melange_runtime.__version__ == importlib.metadata.version("melange-runtime") == os.environ["VERSION"]',
        'cd "$RUNNER_TEMP/template-basic"',
        'IMPORT_ROOT="$(opam exec --color=never -- melpy --where)"',
        'OPAM_PREFIX="$(opam var --color=never prefix)"',
        '[[ "$IMPORT_ROOT" == "$OPAM_PREFIX/"* ]]',
        '[[ "$IMPORT_ROOT" != "$GITHUB_WORKSPACE/"* ]]',
        'opam exec --color=never -- melpy dune-rules --check bin',
        'opam exec --color=never -- dune build',
        'export PYTHONPATH="$IMPORT_ROOT"',
        '"$PYTHON" -m Hello | tee',
        '"$PYTHON" -m Ffi_sqrt | tee',
        '== b"hello\\n"',
        '== b"1.4142135623730951\\n"',
    ]
    cursor = 0
    for command in ordered:
        cursor = runs.index(command, cursor) + len(command)
    for captured in re.findall(r'\$\((opam [^)\n]+)\)', runs):
        assert '--color=never' in captured
    assert not re.search(r'opam show[^\n]*--installed(?:\s|$|\))', runs)
    assert runs.count('opam exec --color=never -- dune build') == 1
    assert runs.count('assert sys.version_info[:2] == (3, 12)') >= 3
    assert runs.rstrip().endswith('[ ! -e "${GITHUB_WORKSPACE}/checkout" ]')


def test_installed_version_query():
    workflow = yaml.safe_load((ROOT / '.github/workflows/clean-install.yml').read_text())
    steps = workflow['jobs']['clean-install']['steps']
    runtime = next(step['run'] for step in steps
                   if step.get('name') == 'Install the runtime from its wheel')
    # Exercise the workflow's exact query/guards using a real installed package;
    # reading dune's version does not pin or install anything in the shared switch.
    query = runtime[runtime.index('VERSION='):runtime.index('export VERSION')]
    assert query.startswith('VERSION="$(opam var --color=never melange-python:version)"\n')
    command = 'set -euo pipefail\n' + query.replace('melange-python', 'dune')
    command += 'printf "%s\\n" "$VERSION"'
    env = opam_environment()
    result = subprocess.run(['bash', '-c', command], check=True, text=True,
                            capture_output=True, env=env)
    assert '\x1b' not in result.stdout
    expected = subprocess.run(['opam', 'var', '--color=never', 'dune:version'], check=True,
                              text=True, capture_output=True, env=env).stdout.strip()
    assert expected and expected != '--'
    assert result.stdout == expected + '\n'
    for args in (['opam', 'var', '--color=never', 'prefix'],
                 ['opam', 'exec', '--color=never', '--', sys.executable,
                  '-c', 'print("opam-exec-stdout")']):
        captured = subprocess.run(args, check=True, text=True, capture_output=True, env=env)
        assert '\x1b' not in captured.stdout
        if args[1] == 'exec':
            assert captured.stdout == 'opam-exec-stdout\n'


def test_archives_without_checkout():
    # A relocated Dune installation substitutes for mutating the shared switch.
    # The disposable source checkout really disappears before pip/template use.
    with tempfile.TemporaryDirectory(prefix='clean-install-') as temporary:
        outside = Path(temporary).resolve()
        assert not outside.is_relative_to(ROOT)
        env = opam_environment()
        for name in ('PYTHONPATH', 'PYTHONHOME', 'MELANGELIB', 'OCAMLPATH'):
            env.pop(name, None)

        def run(*args, cwd=outside):
            result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True)
            assert result.returncode == 0, result.stdout + result.stderr
            return result.stdout

        workspace = outside / 'workspace'
        workspace.mkdir()
        checkout = workspace / 'checkout'
        run('git', 'clone', '--quiet', '--no-local', str(ROOT), str(checkout))
        assert run('git', 'rev-parse', 'HEAD', cwd=checkout) == run('git', 'rev-parse', 'HEAD', cwd=ROOT)
        version = run('opam', 'show', '--color=never', '--just-file', str(checkout / 'melange-python.opam'),
                      '--field=version').strip()
        template = outside / 'template-basic'
        shutil.copytree(checkout / 'templates/basic', template)
        dist = outside / 'runtime-dist'
        run(sys.executable, '-m', 'build', '--no-isolation', '--outdir', str(dist),
            str(checkout / 'runtime/python'))
        assert len(list(dist.glob('*.tar.gz'))) == len(list(dist.glob('*.whl'))) == 1
        run('dune', 'build', '-p', 'melange-python', '@install', cwd=checkout)
        prefix = outside / 'prefix'
        run('dune', 'install', 'melange-python', '--prefix', str(prefix), cwd=checkout)
        relocated = outside / 'relocated'
        prefix.rename(relocated)
        shutil.rmtree(checkout)
        assert not checkout.exists()
        venv = outside / 'runtime-venv'
        run(sys.executable, '-m', 'venv', str(venv))
        python = str(venv / 'bin/python')
        run(python, '-m', 'pip', 'install', '--no-index', '--no-deps', str(next(dist.glob('*.whl'))))
        env['PATH'] = str(relocated / 'bin') + os.pathsep + env['PATH']
        env['OCAMLPATH'] = str(relocated / 'lib')
        import_root = run('opam', 'exec', '--color=never', '--', 'melpy', '--where').strip()
        assert '\x1b' not in import_root
        assert Path(import_root).is_relative_to(relocated)
        probe = run(python, '-I', '-c', 'import importlib.metadata, pathlib, sys, melange_runtime; '
                    'assert pathlib.Path(melange_runtime.__file__).is_relative_to(sys.prefix); '
                    'assert melange_runtime.__version__ == importlib.metadata.version("melange-runtime"); '
                    'print(melange_runtime.__version__); print(sys.version_info[:2])')
        assert probe.splitlines() == [version, str(sys.version_info[:2])]
        # Execute the workflow shell block, including tee and exact byte checks.
        # A relocated install substitutes for the switch prefix. The prefix query
        # itself is tested against real opam above. Exercise this suite's Python
        # version so the same shell audit also runs on latest stable CPython.
        workflow = yaml.safe_load((ROOT / '.github/workflows/clean-install.yml').read_text())
        steps = workflow['jobs']['clean-install']['steps']
        script = next(step['run'] for step in steps
                      if step.get('name') == 'Build and run the isolated template')
        script = script.replace('OPAM_PREFIX="$(opam var --color=never prefix)"',
                                'OPAM_PREFIX="$TEST_PREFIX"')
        script = script.replace('(3, 12)', repr(tuple(sys.version_info[:2])))
        env.update(RUNNER_TEMP=str(outside), GITHUB_WORKSPACE=str(workspace),
                   TEST_PREFIX=str(relocated))
        print(run('bash', '-c', script), end='')
        env['PYTHONPATH'] = import_root
        # README's PYTHONPATH puts the opam-installed runtime before the wheel.
        loaded = run(python, '-c', 'import melange_runtime; print(melange_runtime.__file__)')
        assert Path(loaded.strip()).is_relative_to(Path(import_root))
        assert not checkout.exists()
