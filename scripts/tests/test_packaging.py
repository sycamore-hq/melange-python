# SPDX-License-Identifier: MIT
"""Exercise the installed package independently of upstream Melange's paths."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def plain_diagnostic(text):
    return re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', text)


def test_installed_package(tmp_path):
    def run(*args, cwd=ROOT, env=None):
        return subprocess.run(args, cwd=cwd, env=env, check=True,
                              text=True, capture_output=True).stdout

    opam = ROOT / 'melange-python.opam'
    original = opam.read_bytes()
    run('dune', 'build', 'melange-python.opam')
    assert opam.read_bytes() == original
    assert '# SPDX-License-Identifier: MIT' in opam.read_text()
    # The installed dune-rules command invokes python3 on every use.
    python_dependency = re.findall(r'^\s*"conf-python-3"([^\n]*)$', opam.read_text(), re.M)
    assert python_dependency == ['']  # Unconditional dependency, without {build}.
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
    # Both executables share Cmdliner terms, but their query and target defaults
    # differ. Help must describe the real driver, including after relocation.
    melc = str(ROOT / '_build/default/compiler/bin/melc_main.exe')
    python_help = ' '.join(plain_diagnostic(run(compiler, '--help=plain', env=env)).split())
    js_help = ' '.join(plain_diagnostic(run(melc, '--help=plain', env=env)).split())
    assert 'Print installed Python import root and exit' in python_help
    assert '--where must be used alone' in python_help
    assert 'Print colon-separated JavaScript library search path and exit' in js_help
    assert 'installed Python import root' not in js_help
    assert '--where must be used alone' not in js_help
    assert 'melpy dune-rules [--check] DIR' in python_help
    assert 'dune-rules' not in js_help
    result = subprocess.run([melc, 'dune-rules'], cwd=tmp_path, env=env, text=True, capture_output=True)
    assert result.returncode != 0 and "don't know what to do with dune-rules" in plain_diagnostic(result.stderr)
    assert '(default: Python)' in python_help
    assert '(default: JavaScript)' in js_help
    search_path = run(melc, '--where', env=env)
    paths = search_path.rstrip('\n').split(':')
    assert search_path == ':'.join(paths) + '\n'
    assert paths and all(Path(path).is_absolute() and Path(path).name == 'melange' for path in paths)
    assert '/lib/melange-python/' not in search_path
    # MELANGELIB remains a colon-separated search-path override for melc.
    js_override = dict(env, MELANGELIB=os.pathsep.join((str(tmp_path), str(prefix))))
    assert run(melc, '--where', env=js_override) == js_override['MELANGELIB'] + '\n'
    for invocation in (compiler, 'melpy'):
        assert run(invocation, '--where', cwd=tmp_path, env=env) == str(root) + '\n'
    link = tmp_path / 'melpy-link'
    link.symlink_to(compiler)
    assert run(str(link), '--where', cwd=tmp_path, env=env) == str(root) + '\n'
    chained = tmp_path / 'melpy-chain'
    chained.symlink_to(link)
    assert run(str(chained), '--where', cwd=tmp_path, env=env) == str(root) + '\n'
    assert run('./melpy', '--where', cwd=prefix / 'bin', env=env) == str(root) + '\n'
    assert run('./bin/melpy', '--where', cwd=prefix, env=env) == str(root) + '\n'
    for artifact in ('Stdlib.py', 'Belt.py', 'melange_runtime', '.melange-python-cmj'):
        assert (root / artifact).exists()
    assert str(ROOT) not in str(root)
    for unit in ('Stdlib', 'Belt'):
        installed = root / (unit + '.py')
        library = 'stdlib-py' if unit == 'Stdlib' else 'belt-py'
        assert installed.read_bytes() == (ROOT / '_build/default' / library / 'dist' / installed.name).read_bytes()
        assert 'caml_module.import_unit' in installed.read_text()
    env['PYTHONPATH'] = str(root)
    source = tmp_path / 'hello.ml'
    source.write_text('let () = print_endline "hello"\n')
    for flags in ((), ('--target', 'python'), ('-c',)):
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
    assert '--target python conflicts with compiler target js' in plain_diagnostic(conflict.stderr)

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
        assert ' '.join(plain_diagnostic(run(compiler, '--help=plain', env=env)).split()) == python_help
        assert run(str(link), '--where', cwd=tmp_path, env=env) == str(root) + '\n'
        assert run(str(chained), '--where', cwd=tmp_path, env=env) == str(root) + '\n'
        assert run('./melpy', '--where', cwd=active_prefix / 'bin', env=env) == str(root) + '\n'
        assert run('./bin/melpy', '--where', cwd=active_prefix, env=env) == str(root) + '\n'
        env['PYTHONPATH'] = str(root)
        run(compiler, str(source), cwd=tmp_path, env=env)
        assert run(sys.executable, 'Hello.py', cwd=tmp_path, env=env) == 'hello\n'
        run(compiler, str(belt), cwd=tmp_path, env=env)
        assert run(sys.executable, 'Belt_check.py', cwd=tmp_path, env=env) == 'belt works\n'
        for output in tmp_path.glob('*.py'):
            assert str(ROOT) not in output.read_text()

    # The old prefix no longer exists. Installed libraries stay on PYTHONPATH;
    # user compilation units remain siblings, including in nested packages.
    assert not prefix.exists()
    for package in ('pkg', 'pkg.sub'):
        directory = tmp_path.joinpath(*package.split('.'))
        directory.mkdir(exist_ok=True)
        (directory / '__init__.py').touch()
        hello = directory / 'hello.ml'
        hello.write_text('let () = print_int (Belt.List.length [1; 2])\n')
        run(compiler, 'hello.ml', cwd=directory, env=env)
        assert run(sys.executable, str(directory / 'Hello.py'), cwd=tmp_path, env=env) == '2'
        assert run(sys.executable, '-m', package + '.Hello', cwd=tmp_path, env=env) == '2'
        (directory / 'util.ml').write_text('let size xs = Belt.List.length xs\n')
        hello.write_text('let () =\n'
                         '  let n = Util.size (List.map ((+) 1) [1; 2]) in\n'
                         '  try raise (Failure "caught") with Failure s -> Printf.printf "%d:%s\\n" n s\n')
        run(compiler, 'util.ml', cwd=directory, env=env)
        run(compiler, '-I', '.', 'hello.ml', cwd=directory, env=env)
        for args in ((str(directory / 'Hello.py'),), ('-m', package + '.Hello')):
            assert run(sys.executable, *args, cwd=tmp_path, env=env) == '2:caught\n'
        # Erased module aliases are deferred: importing the wrapper must not
        # import its target until its exported alias is accessed.
        (directory / 'alias.ml').write_text('module Library = Belt\n')
        run(compiler, '-no-alias-deps', 'alias.ml', cwd=directory, env=env)
        assert 'caml_module.import_unit' in (directory / 'Alias.py').read_text()
        lazy_probe = (f'import importlib, sys; a = importlib.import_module("{package}.Alias"); '
                      'assert "Belt" not in sys.modules; '
                      'assert a.Library.List.length({"hd": 1, "tl": {"hd": 2, "tl": 0}}) == 2; '
                      'print("lazy works")')
        assert run(sys.executable, '-c', lazy_probe, cwd=tmp_path, env=env) == 'lazy works\n'
        # An explicit -I dependency compiled into the package retains sibling
        # identity, even when a module with the same name exists on PYTHONPATH.
        extra = tmp_path / ('extra_' + package.replace('.', '_'))
        extra.mkdir()
        (extra / 'util.ml').write_text('let size xs = 99\n')
        run(compiler, 'util.ml', cwd=extra, env=env)
        run(compiler, '-I', str(extra), 'hello.ml', cwd=directory, env=env)
        shadow_env = dict(env, PYTHONPATH=os.pathsep.join((str(extra), str(root))))
        assert run(sys.executable, '-m', package + '.Hello', cwd=tmp_path, env=shadow_env) == '2:caught\n'
        # Even installed-library names can be shadowed by sibling units, as
        # required by first-artifact lookup. Never mask a sibling's inner error.
        sibling = directory / 'Belt.py'
        (directory / 'belt.ml').write_text('module List = struct let length xs = 42 end\n')
        (directory / 'shadow.ml').write_text('let () = print_int (Belt.List.length [1; 2])\n')
        run(compiler, 'belt.ml', cwd=directory, env=env)
        run(compiler, '-I', '.', 'shadow.ml', cwd=directory, env=env)
        assert run(sys.executable, '-m', package + '.Shadow', cwd=tmp_path, env=env) == '42'
        assert run(sys.executable, str(directory / 'Shadow.py'), cwd=tmp_path, env=env) == '42'
        sibling.write_text('raise ModuleNotFoundError("inner failure", name="missing_inner_dependency")\n')
        for probe in (f'import {package}.Hello',
                      f'import {package}.Alias as a; a.Library'):
            check = ('try:\n ' + probe + '\n'
                     'except ModuleNotFoundError as exc:\n'
                     ' assert exc.name == "missing_inner_dependency", exc\n'
                     'else:\n raise AssertionError("sibling error was masked")\n')
            run(sys.executable, '-c', check, cwd=tmp_path, env=env)
        sibling.unlink()

    def fail(*flags, diagnostic):
        result = subprocess.run([compiler, *flags], cwd=tmp_path, env=env,
                                text=True, capture_output=True)
        assert result.returncode != 0
        assert diagnostic in plain_diagnostic(result.stderr)

    # Raw-token validation covers ignored flags, explicit defaults, repeated
    # flags and separators regardless of their position in the argument list.
    extras = ((str(source),), ('-c',), ('-c', '-c'),
              ('--target', 'python'), ('--target=python',), ('--target', 'py'),
              ('--target', 'js'), ('--where',), ('--',), ('-nostdlib',),
              ('--as-ppx',), ('-I', str(root)), ('-o', 'unused.py'),
              ('-color', 'auto'), ('-color', 'always'), ('-bin-annot',),
              ('-mel-no-cross-module-opt',), ('-w', '+a'), ('--version',))
    for extra in extras:
        for flags in (('--where', *extra), (*extra, '--where')):
            result = subprocess.run([compiler, *flags], cwd=tmp_path, env=env,
                                    text=True, capture_output=True)
            assert result.returncode == 124, (flags, result)
            # A separator before --where makes it an operand, which is a
            # compilation error rather than a query; only query-mode errors
            # have the standalone diagnostic.
            if flags[0] != '--':
                assert '--where must be used alone' in plain_diagnostic(result.stderr)
            assert result.stdout == ''
    for flags in (('--help=plain',), ('--where', '--help=plain'),
                  ('--help=plain', '--where')):
        assert 'must be used alone' in ' '.join(plain_diagnostic(run(compiler, *flags, cwd=tmp_path, env=env)).split())
    assert 'Melange' in run(compiler, '--version', cwd=tmp_path, env=env)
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
    assert 'installed Python runtime directory does not exist' in plain_diagnostic(result.stderr)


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
