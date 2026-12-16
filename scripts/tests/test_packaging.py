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
    for namespace in ('lib', 'doc', 'share'):
        assert f'/{namespace}/melange/' not in manifest
    # Every manifest source and explicit destination stays in this package.
    for line in manifest.splitlines():
        if line.startswith('  "'):
            assert '/melange-python/' in line or '/bin/melpy' in line
    assert '/bin/melpy"' in manifest and '/bin/melpy-ppx"' in manifest
    prefix = tmp_path / 'prefix'
    run('dune', 'install', 'melange-python', '--prefix', str(prefix))
    # Preserve the upstream copyright notice and LGPL linking exception,
    # including the relative path referenced by the installed root LICENSE.
    installed_notice = prefix / 'doc/melange-python/compiler/LICENSE'
    assert installed_notice.read_bytes() == (ROOT / 'compiler/LICENSE').read_bytes()
    compiler = str(prefix / 'bin/melpy')
    env = os.environ.copy()
    for name in ("MELANGELIB", "PYTHONPATH", "OCAMLPATH"):
        env.pop(name, None)
    node = shutil.which('node')
    assert node is not None
    env['PATH'] = os.pathsep.join((str(prefix / 'bin'), '/usr/bin', '/bin'))
    root = prefix / 'lib/melange-python/python'
    for invocation in (compiler, 'melpy'):
        assert run(invocation, '--where', cwd=tmp_path, env=env) == str(root) + '\n'
    link = tmp_path / 'melpy-link'
    link.symlink_to(compiler)
    assert run(str(link), '--where', cwd=tmp_path, env=env) == str(root) + '\n'
    for artifact in ('Stdlib.py', 'Belt.py', 'melange_runtime', '.melange-python-cmj'):
        assert (root / artifact).exists()
    assert str(ROOT) not in str(root)
    env['PYTHONPATH'] = str(root)
    source = tmp_path / 'hello.ml'
    source.write_text('let () = print_endline "hello"\n')
    for flags in ((), ('--target', 'python')):
        run(compiler, *flags, str(source), cwd=tmp_path, env=env)
        assert run(sys.executable, 'Hello.py', cwd=tmp_path, env=env) == 'hello\n'
        assert not (tmp_path / 'hello.js').exists()
    run(compiler, '--target', 'js', '-o', 'hello.js', str(source),
        cwd=tmp_path, env=env)
    assert run(node, 'hello.js', cwd=tmp_path, env=env) == 'hello\n'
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

    belt = tmp_path / 'belt_check.ml'
    belt.write_text('let () =\n  assert (List.map ((+) 1) [1; 2] = [2; 3]);\n  assert (String.concat "," ["a"; "b"] = "a,b");\n  assert (Belt.List.length [1; 2] = 2);\n  assert (Belt.Array.get [|7|] 0 = Some 7);\n  assert (Belt.Option.getWithDefault None 8 = 8);\n  (try raise (Failure "caught") with Failure s -> assert (s = "caught"));\n  print_endline "belt works"\n')
    for active_prefix in (prefix, tmp_path / 'relocated'):
        if active_prefix != prefix:
            prefix.rename(active_prefix)
            link.unlink()
            link.symlink_to(active_prefix / 'bin/melpy')
        compiler = str(active_prefix / 'bin/melpy')
        env['PATH'] = os.pathsep.join((str(active_prefix / 'bin'), '/usr/bin', '/bin'))
        root = active_prefix / 'lib/melange-python/python'
        assert run('melpy', '--where', cwd=tmp_path, env=env) == str(root) + '\n'
        assert run(str(link), '--where', cwd=tmp_path, env=env) == str(root) + '\n'
        env['PYTHONPATH'] = str(root)
        run(compiler, str(source), cwd=tmp_path, env=env)
        assert run(sys.executable, 'Hello.py', cwd=tmp_path, env=env) == 'hello\n'
        run(compiler, str(belt), cwd=tmp_path, env=env)
        assert run(sys.executable, 'Belt_check.py', cwd=tmp_path, env=env) == 'belt works\n'
        for output in tmp_path.glob('*.py'):
            assert str(ROOT) not in output.read_text()

    def fail(*flags, diagnostic):
        result = subprocess.run([compiler, *flags], cwd=tmp_path, env=env,
                                text=True, capture_output=True)
        assert result.returncode != 0
        assert diagnostic in re.sub(r'\x1b\[[0-9;]*m', '', result.stderr)

    for flags in ((str(source),), ('--target', 'js'), ('-nostdlib',), ('-I', str(root)),
                  ('--as-ppx',), ('-o', 'unused.py')):
        fail('--where', *flags, diagnostic='--where accepts only')
    assert run(compiler, '--where', '--target', 'python', cwd=tmp_path, env=env) == str(root) + '\n'
    # Explicit -I wins over MELANGELIB; the latter replaces installed defaults.
    override = tmp_path / 'override'
    override.mkdir()
    custom = override / 'custom.mli'
    custom.write_text('val x : int\n')
    run(compiler, str(custom), cwd=tmp_path, env=env)
    use_custom = tmp_path / 'use_custom.ml'
    use_custom.write_text('let x = Custom.x\n')
    run(compiler, '-I', str(override), '--mel-cmi-only', str(use_custom), cwd=tmp_path, env=env)
    alternate = tmp_path / 'alternate'
    shutil.copytree(root, alternate)
    shutil.copy(override / 'custom.cmi', alternate)
    env['MELANGELIB'] = str(alternate)
    run(compiler, '--mel-cmi-only', str(use_custom), cwd=tmp_path, env=env)
    # A conflicting signature in MELANGELIB must lose to explicit -I.
    custom.write_text('val x : string\n')
    run(compiler, str(custom), cwd=tmp_path, env=env)
    use_custom.write_text('let x : string = Custom.x\n')
    run(compiler, '-I', str(override), '--mel-cmi-only', str(use_custom), cwd=tmp_path, env=env)
    env.pop('MELANGELIB')
    fail('-nostdlib', str(source), diagnostic='Unbound module Stdlib')
    root.rename(root.with_name('hidden-python'))
    fail('--where', diagnostic='installed Python runtime directory does not exist')
    # Development executables have no installed root and must say so.
    build_compiler = ROOT / '_build/default/compiler/bin/melpy_main.exe'
    result = subprocess.run([str(build_compiler), '--where'], text=True, capture_output=True)
    assert result.returncode != 0
    assert 'installed Python runtime directory does not exist' in result.stderr


def test_python_install_completeness():
    text = (ROOT / 'packaging.inc').read_text()
    entries = re.findall(r'\(([^\s()]+) as (python/[^\s()]+)\)', text)
    assert len({dest for _, dest in entries}) == len(entries)
    expected = {}
    for library in ('stdlib-py', 'belt-py'):
        dune = (ROOT / library / 'dune.inc').read_text()
        for artifact in re.findall(r'(?<![\w/])dist/([^\s()]+\.(?:cmi|cmj|py))', dune):
            if '/' not in artifact or artifact.startswith('.melange-python-cmj/'):
                expected.setdefault('python/' + artifact, library + '/dist/' + artifact)
    for file in (ROOT / 'runtime/python/melange_runtime').glob('*.py'):
        expected['python/melange_runtime/' + file.name] = str(file.relative_to(ROOT))
    assert dict((dest, source) for source, dest in entries) == expected
    assert not any('__pycache__' in source or '/tests/' in source for source, _ in entries)
