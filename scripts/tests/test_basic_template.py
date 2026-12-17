# SPDX-License-Identifier: MIT
"""Build and run the committed template using only a relocated installation."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / 'templates/basic'


def test_basic_template():
    # Do not depend on pytest's basetemp: callers may put that in the checkout.
    with tempfile.TemporaryDirectory(prefix='basic-template-') as temporary:
        outside = Path(temporary).resolve()
        assert not outside.is_relative_to(ROOT)

        def run(*args, cwd=outside, env=None):
            result = subprocess.run(args, cwd=cwd, env=env, text=True,
                                    capture_output=True)
            assert result.returncode == 0, result.stdout + result.stderr
            assert not re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', result.stderr)
            return result.stdout

        # Dune may print progress to stderr while building/installing the repo.
        def install(*args):
            subprocess.run(args, cwd=ROOT, check=True, capture_output=True,
                           text=True)

        install('dune', 'build', '-p', 'melange-python', '@install')
        prefix = outside / 'prefix'
        install('dune', 'install', 'melange-python', '--prefix', str(prefix))
        relocated = outside / 'relocated prefix with spaces'
        prefix.rename(relocated)
        assert not prefix.exists()
        env = os.environ.copy()
        for name in ('PYTHONPATH', 'PYTHONHOME', 'MELANGELIB', 'OCAMLPATH'):
            env.pop(name, None)
        # Run README's literal python3 with the interpreter running this suite.
        python_bin = outside / 'python bin'
        python_bin.mkdir()
        (python_bin / 'python3').symlink_to(sys.executable)
        env['PATH'] = os.pathsep.join((str(python_bin), str(relocated / 'bin'), env['PATH']))
        env['OCAMLPATH'] = str(relocated / 'lib')
        import_root = run('melpy', '--where', env=env).strip()
        assert import_root == str(relocated / 'lib/melange-python/python')
        assert not list(relocated.rglob('templates'))
        readme = (TEMPLATE / 'README.md').read_text()
        blocks = re.findall(r'```sh\n(.*?)```', readme, re.S)
        commands = [line for block in blocks for line in block.splitlines()]
        assert commands[:2] == ['melpy dune-rules --check bin', 'dune build']
        expected = ['', None, 'hello\n', '1.4142135623730951\n',
                    'hello\n', '1.4142135623730951\n', '']
        assert len(commands) == len(expected)
        committed = (TEMPLATE / 'bin/dune.inc').read_bytes()
        assert str(ROOT).encode() not in committed
        assert str(relocated).encode() not in committed
        for sandbox in ('copy', 'symlink'):
            package = outside / ('project ' + sandbox)
            shutil.copytree(TEMPLATE, package)
            assert not list(package.rglob('_build'))
            # Force the sandbox mode while executing README's plain dune build.
            sandbox_env = dict(env, DUNE_SANDBOX=sandbox)
            for command, stdout in zip(commands, expected):
                actual = run('sh', '-eu', '-c', command, cwd=package,
                             env=sandbox_env)
                if stdout is not None:
                    assert actual == stdout
                assert (package / 'bin/dune.inc').read_bytes() == committed
            output = package / '_build/default/bin/dist'
            assert (output / 'Hello.py').is_file()
            assert (output / 'Ffi_sqrt.py').is_file()
            # Also run from an unrelated cwd using absolute script paths.
            runtime_env = dict(env, PYTHONPATH=import_root)
            for module, stdout in (('Hello', 'hello\n'),
                                   ('Ffi_sqrt', '1.4142135623730951\n')):
                assert run(sys.executable, '-m', module, cwd=output,
                           env=runtime_env) == stdout
                assert run(sys.executable, str(output / (module + '.py')),
                           env=runtime_env) == stdout
