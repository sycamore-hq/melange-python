# SPDX-License-Identifier: MIT
"""Generate and build a user package outside the checkout, including relocation."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def plain_diagnostic(text):
    return re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', text)


def test_installed_dune_rules(tmp_path):
    def run(*args, cwd=tmp_path, env=None, check=True):
        result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True)
        if check:
            assert result.returncode == 0, result.stdout + result.stderr
        return result

    run('dune', 'build', '-p', 'melange-python', '@install', cwd=ROOT)
    prefix = tmp_path / 'prefix'
    run('dune', 'install', 'melange-python', '--prefix', str(prefix), cwd=ROOT)
    package = tmp_path / "user package's sources"
    package.mkdir()
    (package / 'dune-project').write_text('(lang dune 3.21)\n(using directory-targets 0.1)\n')
    (package / 'dune').write_text('(include dune.inc)\n')
    sources = {
        'base.ml': 'let values = Belt.Array.map [|20; 22|] (fun x -> x)\n',
        'base.mli': 'val values : int array\n',
        'answer.ml': 'let value = Array.fold_left (+) 0 Base.values\n',
        'main.ml': 'external sqrt : float -> float = "sqrt" [@@mel.module "math"]\nlet () = print_int Answer.value; print_newline (); print_float (sqrt 2.); print_newline ()\n',
    }
    for name, content in sources.items():
        (package / name).write_text(content)
    mixed = tmp_path / 'mixed root project'
    mixed.mkdir()
    (mixed / 'dune-project').write_text('(lang dune 3.21)\n(using directory-targets 0.1)\n')
    (mixed / 'dune').write_text('(executable (name main))\n(include dune.inc)\n')
    (mixed / 'main.ml').write_text('let () = print_endline "ok"\n')
    # Only cache directories within the import root are excluded, regardless
    # of whether an installation ancestor happens to have the same name.
    python_root = prefix / 'lib/melange-python/python'
    # Probe dynamic inventory discovery beyond the compiler's pinned units.
    (python_root / 'Inventory_only.py').write_text('value = 1\n')
    (python_root / 'inventory_pkg').mkdir()
    (python_root / 'inventory_pkg/__init__.py').write_text('')
    (python_root / 'inventory_namespace').mkdir()
    cache = python_root / '__pycache__'
    cache.mkdir(exist_ok=True)
    (cache / 'not_a_library.py').write_text('raise AssertionError("cache imported")\n')
    initial_rules = None
    for active in (prefix, tmp_path / 'relocated prefix/__pycache__/installed'):
        if active != prefix:
            active.parent.mkdir(parents=True)
            prefix.rename(active)
            assert not prefix.exists()
        env = os.environ.copy()
        for name in ('MELANGELIB', 'PYTHONPATH', 'OCAMLPATH'):
            env.pop(name, None)
        env['PATH'] = str(active / 'bin') + os.pathsep + env['PATH']
        env['OCAMLPATH'] = str(active / 'lib')
        compiler = str(active / 'bin/melpy')
        root = run(compiler, '--where', env=env).stdout.strip()
        assert root == str(active / 'lib/melange-python/python')
        if initial_rules is not None:
            # Relocation alone must leave the existing committed include valid.
            before = (package / 'dune.inc').read_bytes()
            run(compiler, 'dune-rules', '--check', '.', cwd=package, env=env)
            assert before == initial_rules.encode('utf-8')
        help_text = plain_diagnostic(run(compiler, 'dune-rules', '--help', env=env).stdout)
        assert help_text.startswith('usage: melpy dune-rules ')
        assert 'gen_py_rules.py' not in help_text
        for unsupported in ('--py-library', '--belt-library', '--mt-library', '--stdlib', '--ppx', '--installed'):
            assert unsupported not in help_text
            result = run(compiler, 'dune-rules', unsupported, str(package), env=env, check=False)
            assert result.returncode == 2
            assert f'unrecognized arguments: {unsupported}' in plain_diagnostic(result.stderr)
            assert 'Traceback' not in plain_diagnostic(result.stderr)
        assert 'DUNE RULES' in plain_diagnostic(run(compiler, '--help=plain', env=env).stdout)
        melc = str(ROOT / '_build/default/compiler/bin/melc_main.exe')
        assert 'DUNE RULES' not in plain_diagnostic(run(melc, '--help=plain', env=env).stdout)
        run(compiler, 'dune-rules', '--', str(package), env=env)
        target = package / 'dune.inc'
        rules = target.read_text()
        assert str(ROOT) not in rules and str(prefix) not in rules and str(active) not in rules
        assert 'scripts/' not in rules
        assert '%{lib:melange-python:' in rules
        assert 'not_a_library.py' not in rules
        if initial_rules is not None:
            assert target.read_bytes() == before
            assert rules == initial_rules
        initial_rules = rules
        run(compiler, 'dune-rules', '--check', str(package), env=env)
        run('dune', 'clean', cwd=package, env=env)
        run('dune', 'build', '--sandbox=symlink', cwd=package, env=env)
        env['PYTHONPATH'] = root
        output = package / '_build/default/dist'
        assert {'Base.py', 'Answer.py', 'Main.py', '__init__.py'} <= {p.name for p in output.iterdir()}
        assert run(sys.executable, '-m', 'Main', cwd=output, env=env).stdout == '42\n1.41421356237\n'
        collision = tmp_path / ('collision ' + active.name)
        collision.mkdir()
        (collision / 'dune-project').write_text((package / 'dune-project').read_text())
        (collision / 'dune').write_text('(include dune.inc)\n')
        (collision / 'main.ml').write_text('let () = print_int (List.length (ArrayLabels.to_list [|1;2|]))\n')
        include = collision / 'dune.inc'
        cases = (
            {'array.ml': 'let count = 40\n'},
            {'array.mli': 'val count : int\n'},
            {'melange_runtime.ml': 'let count = 40\n'},
            {'inventory_only.ml': 'let count = 40\n'},
            {'inventory_pkg.ml': 'let count = 40\n'},
            {'inventory_namespace.ml': 'let count = 40\n'},
            {'js.ml': 'let count = 40\n'},
            {'ARRAY.ml': 'let count = 40\n', 'array.mli': 'val count : int\n',
             'belt.ml': 'let count = 40\n', 'stdlib.ml': 'let count = 40\n',
             'list.ml': 'let count = 40\n', 'melange_runtime.ml': 'let count = 40\n'},
        )
        for files in cases:
            for name, text in files.items():
                (collision / name).write_text(text)
            expected_names = {'array': 'Array', 'belt': 'Belt', 'stdlib': 'Stdlib',
                              'list': 'List', 'melange_runtime': 'melange_runtime',
                              'inventory_only': 'Inventory_only', 'inventory_pkg': 'inventory_pkg',
                              'inventory_namespace': 'inventory_namespace', 'js': 'Js'}
            lines = []
            for name in sorted(files):
                stem = Path(name).stem
                lines.append(f'  {name} ({stem[0].upper() + stem[1:]}) conflicts with installed {expected_names[stem.lower()]}')
            diagnostic = ('local module names conflict with installed libraries:\n'
                          + '\n'.join(lines)
                          + '\nRename the conflicting local modules before running melpy dune-rules again.\n')
            # Reject before creating a missing include or changing arbitrary bytes.
            for existing in (None, b'preserve existing include\x00\xff\r\n'):
                if include.exists():
                    include.unlink()
                if existing is not None:
                    include.write_bytes(existing)
                for flags in ((), ('--check',)):
                    result = run(compiler, 'dune-rules', *flags, '.', cwd=collision, env=env, check=False)
                    assert result.returncode == 1
                    assert plain_diagnostic(result.stderr) == diagnostic
                    if existing is not None:
                        assert include.read_bytes() == existing
                    else:
                        assert not include.exists()
            for name in files:
                (collision / name).unlink()
        (collision / 'array.ml').write_text('let count = 40\n')
        (collision / 'array.ml').rename(collision / 'local_array.ml')
        run(compiler, 'dune-rules', '.', cwd=collision, env=env)
        run(compiler, 'dune-rules', '--check', '.', cwd=collision, env=env)
        run('dune', 'build', '--sandbox=copy', cwd=collision, env=env)
        assert run(sys.executable, '-m', 'Main', cwd=collision / '_build/default/dist', env=env).stdout == '2'
        discovery = tmp_path / ('discovery ' + active.name)
        discovery.mkdir()
        (discovery / 'dune-project').write_text((package / 'dune-project').read_text())
        (discovery / 'dune').write_text('(include dune.inc)\n')
        (discovery / 'base.ml').write_text('let x = 1\n')
        (discovery / 'main.ml').write_text('let () = print_int Base.x\n')
        clean = dict(env)
        clean.pop('OCAMLPARAM', None)
        run(compiler, 'dune-rules', '.', cwd=discovery, env=clean)
        expected = (discovery / 'dune.inc').read_bytes()
        shadow = discovery / 'python shadow'
        shadow.mkdir()
        for directory in (discovery, shadow):
            (directory / 'argparse.py').write_text('raise RuntimeError("shadow argparse loaded")\n')
            (directory / 'sitecustomize.py').write_text('raise RuntimeError("shadow sitecustomize loaded")\n')
        ambient = dict(env, OCAMLPARAM='_,open=Main',
                       PYTHONPATH=os.pathsep.join((str(shadow), str(discovery))),
                       PYTHONHOME=str(shadow / 'bogus home'))
        for sandbox in ('copy', 'symlink'):
            result = run(compiler, 'dune-rules', '.', cwd=discovery, env=ambient)
            assert not result.stderr
            assert (discovery / 'dune.inc').read_bytes() == expected
            run(compiler, 'dune-rules', '--check', '.', cwd=discovery, env=ambient)
            # Every compiler override stripped from actions is also stripped
            # during discovery, even those that would break Dune's own startup.
            hostile = dict(ambient, MELANGELIB=str(shadow), OCAMLLIB=str(shadow),
                           CAMLLIB=str(shadow), BUILD_PATH_PREFIX_MAP='invalid',
                           OCAML_BINANNOT_WITHENV='1', MELANGE_INTERNAL_RUNTIME_PRIMS=str(shadow / 'inventory'),
                           MELANGE_INTERNAL_PY_LIBRARY='1')
            run(compiler, 'dune-rules', '.', cwd=discovery, env=hostile)
            run(compiler, 'dune-rules', '--check', '.', cwd=discovery, env=hostile)
            assert (discovery / 'dune.inc').read_bytes() == expected
            run('dune', 'clean', cwd=discovery, env=ambient)
            run('dune', 'build', '--sandbox=' + sandbox, cwd=discovery, env=ambient)
            run('dune', 'build', '--sandbox=' + sandbox, cwd=discovery, env=ambient)
            assert run(sys.executable, '-m', 'Main', cwd=discovery / '_build/default/dist', env=env).stdout == '1'
            run(compiler, 'dune-rules', '--check', '.', cwd=discovery, env=ambient)
        # Ambient include overrides must neither break declared libraries nor
        # admit an external CMI that Dune cannot track across incremental builds.
        external = tmp_path / ('external ' + active.name)
        external.mkdir()
        custom = external / 'custom.mli'
        custom.write_text('val x : int\n')
        run(compiler, '-c', 'custom.mli', cwd=external, env=env)
        poisoned = dict(env, MELANGELIB=os.pathsep.join((str(external), root, root + '/.melange-python-cmj')))
        undeclared = tmp_path / ('undeclared ' + active.name)
        undeclared.mkdir()
        (undeclared / 'dune-project').write_text((package / 'dune-project').read_text())
        (undeclared / 'dune').write_text('(include dune.inc)\n')
        main = undeclared / 'main.ml'
        for sandbox in ('copy', 'symlink'):
            bogus = dict(env, MELANGELIB=str(external / 'does not exist'),
                         OCAMLPARAM='_,I=' + str(external),
                         MELANGE_INTERNAL_RUNTIME_PRIMS=str(external / 'inventory'),
                         MELANGE_INTERNAL_PY_LIBRARY='1')
            run(compiler, 'dune-rules', '--check', str(package), env=bogus)
            run('dune', 'clean', cwd=package, env=bogus)
            run('dune', 'build', '--sandbox=' + sandbox, cwd=package, env=bogus)
            # Force a real incremental recompilation as well as a cached build.
            (package / 'main.ml').write_text(sources['main.ml'] + '\n')
            run('dune', 'build', '--sandbox=' + sandbox, cwd=package, env=bogus)
            run('dune', 'build', '--sandbox=' + sandbox, cwd=package, env=bogus)
            assert run(sys.executable, '-m', 'Main', cwd=output, env=bogus).stdout == '42\n1.41421356237\n'
            (package / 'main.ml').write_text(sources['main.ml'])
            assert not (external / 'inventory').exists()
            # Seed a successful tracked build, then try the undeclared external
            # interface on both incremental and clean actions, before/after change.
            main.write_text('let f () : int = 1\n')
            run(compiler, 'dune-rules', str(undeclared), env=poisoned)
            run('dune', 'clean', cwd=undeclared, env=poisoned)
            run('dune', 'build', '--sandbox=' + sandbox, cwd=undeclared, env=poisoned)
            main.write_text('let f () : int = Custom.x\n')
            for declaration in ('val x : int\n', 'val x : string\n'):
                custom.write_text(declaration)
                run(compiler, '-c', 'custom.mli', cwd=external, env=env)
                run(compiler, 'dune-rules', '--check', str(undeclared), env=poisoned)
                for clean in (False, True):
                    if clean:
                        run('dune', 'clean', cwd=undeclared, env=poisoned)
                    result = run('dune', 'build', '--sandbox=' + sandbox, cwd=undeclared,
                                 env=poisoned, check=False)
                    assert result.returncode != 0
                    assert 'Unbound module Custom' in plain_diagnostic(result.stderr)
        # The include must preserve Dune's implicit default alias: both native
        # and Python targets are built, including after prefix relocation.
        run(compiler, 'dune-rules', str(mixed), env=env)
        run(compiler, 'dune-rules', '--check', str(mixed), env=env)
        run('dune', 'clean', cwd=mixed, env=env)
        run('dune', 'build', '--sandbox=copy', cwd=mixed, env=env)
        native = mixed / '_build/default/main.exe'
        mixed_output = mixed / '_build/default/dist'
        assert native.exists() and (mixed_output / 'Main.py').exists()
        assert run(str(native), cwd=mixed, env=env).stdout == 'ok\n'
        assert run(sys.executable, '-m', 'Main', cwd=mixed_output, env=env).stdout == 'ok\n'
        run('dune', 'clean', cwd=mixed, env=env)
        run('dune', 'build', '@py', '--sandbox=copy', cwd=mixed, env=env)
        assert (mixed_output / 'Main.py').exists()
        assert not native.exists()
        for change in ('add', 'remove', 'rename', 'dependency', 'modified', 'utf16', 'invalid_utf8', 'missing'):
            if change == 'add':
                (package / 'extra.ml').write_text('let x = 1\n')
            elif change == 'remove':
                (package / 'answer.ml').unlink()
            elif change == 'rename':
                (package / 'answer.ml').rename(package / 'other.ml')
            elif change == 'dependency':
                (package / 'main.ml').write_text('let () = print_int Base.values.(0)\n')
            elif change == 'modified':
                target.write_text(rules + '\n')
            elif change == 'utf16':
                target.write_bytes(rules.encode('utf-16'))
            elif change == 'invalid_utf8':
                target.write_bytes(b'\xff\xfe\x80')
            else:
                target.unlink()
            result = run(compiler, 'dune-rules', '--check', str(package), env=env, check=False)
            assert result.returncode != 0
            expected_repair = shlex.join(['melpy', 'dune-rules', '--', str(package)])
            assert plain_diagnostic(result.stderr) == f'{target}: stale; run {expected_repair}\n'
            assert 'scripts/gen_py_rules.py' not in plain_diagnostic(result.stderr)
            repair = plain_diagnostic(result.stderr).strip().split('stale; run ', 1)[1]
            subprocess.run(repair, shell=True, env=env, check=True)
            run(compiler, 'dune-rules', '--check', '--', str(package), env=env)
            if change in ('utf16', 'invalid_utf8'):
                assert target.read_bytes() == rules.encode('utf-8')
            for source in package.glob('*.ml*'):
                source.unlink()
            for name, content in sources.items():
                (package / name).write_text(content)
            run(compiler, 'dune-rules', '--', str(package), env=env)
        # The installed command shares ocamldep planning, including cycle errors.
        (package / 'base.ml').write_text('let values = [|Answer.value|]\n')
        result = run(compiler, 'dune-rules', str(package), env=env, check=False)
        assert result.returncode != 0 and 'dependency cycle' in plain_diagnostic(result.stderr)
        (package / 'base.ml').write_text(sources['base.ml'])
