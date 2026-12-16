# SPDX-License-Identifier: MIT
"""Exercise the installed package independently of upstream Melange's paths."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def test_installed_package(tmp_path):
    def run(*args, cwd=ROOT, env=None):
        return subprocess.run(args, cwd=cwd, env=env, check=True,
                              text=True, capture_output=True).stdout

    opam = ROOT / 'melange-python.opam'
    original = opam.read_bytes()
    run('dune', 'build', 'melange-python.opam')
    assert opam.read_bytes() == original
    assert '# SPDX-License-Identifier: MIT' in opam.read_text()
    for flags in ((), ('--strict',)):
        assert 'Passed.' in run('opam', 'lint', *flags, str(opam))
    run('dune', 'build', '-p', 'melange-python', '@install')
    manifest = (ROOT / '_build/default/melange-python.install').read_text()
    assert not re.search(r'/bin/(melc|melppx)(?:"|\s)', manifest)
    assert '/lib/melange/' not in manifest
    assert '/bin/melpy"' in manifest and '/bin/melpy-ppx"' in manifest
    prefix = tmp_path / 'prefix'
    run('dune', 'install', 'melange-python', '--prefix', str(prefix))
    # Preserve the upstream copyright notice and LGPL linking exception,
    # including the relative path referenced by the installed root LICENSE.
    installed_notice = prefix / 'doc/melange-python/compiler/LICENSE'
    assert installed_notice.read_bytes() == (ROOT / 'compiler/LICENSE').read_bytes()
    compiler = str(prefix / 'bin/melpy')
    env = os.environ.copy()
    env.pop('MELANGELIB', None)
    node = shutil.which('node')
    assert node is not None
    for file in (prefix / 'lib/melange-python/python').glob('*.py'):
        shutil.copy(file, tmp_path)
    shutil.copytree(ROOT / 'runtime/python/melange_runtime',
                    tmp_path / 'melange_runtime')
    source = tmp_path / 'probe.ml'
    source.write_text('let () = print_endline "packaging works"\n')
    for flags in ((), ('--target', 'python')):
        run(compiler, *flags, str(source), cwd=tmp_path, env=env)
        assert run(sys.executable, 'Probe.py', cwd=tmp_path) == 'packaging works\n'
        assert not (tmp_path / 'probe.js').exists()
    run(compiler, '--target', 'js', '-o', 'probe.js', str(source),
        cwd=tmp_path, env=env)
    assert run('node', 'probe.js', cwd=tmp_path) == 'packaging works\n'
    run(str(prefix / 'bin/melpy-ppx'), '--help', cwd=tmp_path, env=env)

    # Restrict PATH to this prefix plus real system tools: upstream melppx and
    # the opam-installed compiler must never satisfy a rewriter invocation.
    env['PATH'] = os.pathsep.join((str(prefix / 'bin'), '/usr/bin', '/bin'))
    assert shutil.which('melppx', path=env['PATH']) is None
    raw = tmp_path / 'raw.ml'
    raw.write_text('let x : int = [%py.raw "1"]\n')
    run(compiler, '-ppx', 'melpy --as-ppx', '--mel-cmi-only', str(raw),
        cwd=tmp_path, env=env)
    run(compiler, '-ppx', 'melpy-ppx', '--mel-cmi-only', str(raw),
        cwd=tmp_path, env=env)
    js = tmp_path / 'config.ml'
    js.write_text('[@@@mel.config { flags = [| "-unsafe" |] }]\n'
                  'let () = print_endline "js"\n')
    for flags in ((), ('-ppx', 'melpy --as-ppx')):
        run(compiler, '--target', 'js', *flags, '-o', 'config.js', str(js),
            cwd=tmp_path, env=env)
        assert run(node, 'config.js', cwd=tmp_path, env=env) == 'js\n'
    conflict = subprocess.run(
        [compiler, '--target', 'js', '-ppx', 'melpy --as-ppx --target python',
         '--mel-cmi-only', str(source)], cwd=tmp_path, env=env,
        text=True, capture_output=True)
    assert conflict.returncode != 0
    assert '--target python conflicts with compiler target js' in conflict.stderr
