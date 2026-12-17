# SPDX-License-Identifier: MIT
"""Dependency planning, committed rules, and real Dune incremental builds."""
import importlib.util
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/gen_py_rules.py'
spec = importlib.util.spec_from_file_location('gen_py_rules', SCRIPT)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


def source(root, name, text='let x = 1\n'):
    (root / name).write_text(text)


def test_dependencies_and_interface_order(tmp_path):
    source(tmp_path, 'a.ml', 'let f x = B.x + x\n')
    source(tmp_path, 'a.mli', 'val f : int -> int\n')
    source(tmp_path, 'b.ml')
    source(tmp_path, 'b.mli', 'val x : int\n')
    order, deps = gen.dependencies(tmp_path)
    assert order.index('b.ml') < order.index('a.ml')
    assert order.index('a.mli') < order.index('a.ml')
    assert deps['a.ml'] == ['b']
    assert deps['a.mli'] == []
    assert gen.generate(tmp_path) == gen.generate(tmp_path)
    interface_rule = gen.generate(tmp_path).split('(rule')[1]
    assert 'dist/b.cmi' not in interface_rule



def test_interface_dependencies_are_separate(tmp_path):
    source(tmp_path, 'a.ml', 'let x : B.t = B.x\n')
    source(tmp_path, 'a.mli', 'val x : B.t\n')
    source(tmp_path, 'b.ml', 'type t = int\nlet x = 1\n')
    source(tmp_path, 'b.mli', 'type t = int\nval x : t\n')
    order, deps = gen.dependencies(tmp_path)
    assert deps['a.mli'] == ['b']
    assert order.index('b.mli') < order.index('a.mli')
    rules = gen.generate(tmp_path)
    rule = next(r for r in rules.split('(rule') if '(dir _py_a_mli)' in r)
    assert 'dist/b.cmi' in rule
    assert 'dist/B.py' not in rule and 'dist/.melange-python-cmj/b.cmj' not in rule


def test_interface_can_break_cycle(tmp_path):
    source(tmp_path, 'a.ml', 'let x = B.x\n')
    source(tmp_path, 'a.mli', 'val x : int\n')
    source(tmp_path, 'b.ml', 'let x = 1\nlet f () = A.x\n')
    source(tmp_path, 'b.mli', 'val x : int\nval f : unit -> int\n')
    # Implementations consume Python metadata, so this is still an unsupported
    # compilation cycle even though OCaml interfaces alone could break it.
    with pytest.raises(ValueError, match='dependency cycle'):
        gen.generate(tmp_path)


@pytest.mark.parametrize('files,message', [
    ({'a.ml': 'let x = B.x', 'b.ml': 'let x = A.x'}, 'cycle: a.ml -> b.ml -> a.ml'),
    ({'a.mli': 'val x : int'}, 'missing implementation'),
    ({'a.ml': '', 'A.ml': ''}, 'duplicate case-insensitive'),
    ({}, 'no OCaml sources'),
])
def test_invalid_packages(tmp_path, files, message):
    for name, text in files.items():
        source(tmp_path, name, text)
    with pytest.raises(ValueError, match=message):
        gen.generate(tmp_path)


def test_cli_check(tmp_path):
    source(tmp_path, 'a.ml')
    command = [sys.executable, str(SCRIPT), str(tmp_path)]
    subprocess.run(command, check=True)
    assert subprocess.run(command + ['--check']).returncode == 0
    source(tmp_path, 'b.ml')
    result = subprocess.run(command + ['--check'], capture_output=True, text=True)
    assert result.returncode == 1
    assert 'stale' in result.stderr


@pytest.mark.parametrize('package', ['tests/packages/two_modules', 'tests/packages/three_modules',
                                     'tests/packages/interface_only', 'test/hello'])
def test_committed_rules(package):
    directory = ROOT / package
    assert gen.generate(directory) == (directory / 'dune.inc').read_text()


def test_dune_incremental_and_native():
    # Unique source directory in this workspace: share the expensive compiler
    # build, never edit committed fixtures, and permit concurrent test runs.
    with tempfile.TemporaryDirectory(prefix='incremental-', dir=ROOT / 'tests/packages') as name:
        package = Path(name)
        for path in (ROOT / 'tests/packages/three_modules').iterdir():
            if path.is_file():
                shutil.copyfile(path, package / path.name)
        (package / 'dune.inc').write_text(gen.generate(package))
        relative = package.relative_to(ROOT)
        output = ROOT / '_build/default' / relative / 'dist'

        def build():
            result = subprocess.run(['dune', 'build', f'@{relative}/py', '--display=short'],
                                    cwd=ROOT, capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            return result.stderr + result.stdout

        build()
        environment = os.environ.copy()
        environment.pop('PYTHONPATH', None)
        environment['PYTHONDONTWRITEBYTECODE'] = '1'
        actual = subprocess.check_output([sys.executable, '-m', 'Main'], cwd=output, env=environment)
        assert actual == b'42\n'
        assert 'Bar.add(20, 22)' in (output / 'Foo.py').read_text()
        native = package / 'native'
        native.mkdir()
        for path in package.glob('*.ml*'):
            shutil.copyfile(path, native / path.name)
        subprocess.run(['ocamlc', '-o', 'main', 'bar.mli', 'bar.ml', 'foo.ml', 'main.ml'],
                       cwd=native, check=True)
        assert subprocess.check_output([str(native / 'main')]) == actual

        def snapshot():
            return {str(p.relative_to(output)): p.stat().st_mtime_ns
                    for p in output.rglob('*') if p.is_file()}

        before = snapshot()
        source(package, 'bar.ml', 'let add a b = a + b + 1\n')
        log = build()
        print('bar.ml rebuild:\n' + log)
        after = snapshot()
        changed = {p for p in before if before[p] != after[p]}
        assert 'Bar.py' in changed
        assert 'bar.cmi' not in changed
        assert 'Util.py' not in changed
        assert '__init__.py' not in changed
        assert not any(p.startswith('melange_runtime/') for p in changed)
        assert '_py_bar_ml' in log and '_py_foo_ml' in log and '_py_main_ml' in log
        assert '_py_util_ml' not in log and '_py_bar_mli' not in log
        assert subprocess.check_output([sys.executable, '-m', 'Main'], cwd=output, env=environment) == b'43\n'
        source(package, 'main.ml', 'let () = print_int (Foo.answer () + 1); print_newline ()\n')
        log = build()
        print('main.ml rebuild:\n' + log)
        assert '_py_main_ml' in log
        assert '_py_foo_ml' not in log and '_py_bar_ml' not in log
        final = snapshot()
        assert {p for p in after if after[p] != final[p]} == {'Main.py', '.melange-python-cmj/main.cmj'}


def test_interface_only_dependencies_in_symlink_sandbox():
    with tempfile.TemporaryDirectory(prefix='interface-', dir=ROOT / 'tests/packages') as name:
        package = Path(name)
        for path in (ROOT / 'tests/packages/interface_only').iterdir():
            if path.is_file():
                shutil.copyfile(path, package / path.name)
        rules = gen.generate(package)
        (package / 'dune.inc').write_text(rules)
        for stage in ('a_ml', 'c_mli', 'd_mli', 'c_ml', 'd_ml'):
            rule = next(r for r in rules.split('(rule') if f'(dir _py_{stage})' in r)
            assert 'dist/b.cmi' in rule
            # B occurs only in the signatures, so its Python implementation
            # must not become a compilation dependency of these units.
            assert 'dist/B.py' not in rule
        result = subprocess.run(['dune', 'build', '--sandbox=symlink',
                                 f'@{package.relative_to(ROOT)}/py', '--display=short'],
                                cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        environment = os.environ.copy()
        environment.pop('PYTHONPATH', None)
        environment['PYTHONDONTWRITEBYTECODE'] = '1'
        output = ROOT / '_build/default' / package.relative_to(ROOT) / 'dist'
        assert subprocess.check_output([sys.executable, '-m', 'Main'],
                                       cwd=output, env=environment) == b'43\n'


@pytest.mark.parametrize('name', ['sqrt', 'raw', 'value_error'])
def test_ffi_committed_rules(name):
    package = ROOT / 'tests/ffi' / name
    options = dict(ppx='melppx', py_library=name == 'value_error')
    assert gen.generate(package, **options) == (package / 'dune.inc').read_text()
    command = [sys.executable, str(SCRIPT), str(package), '--ppx', 'melppx', '--check']
    if options['py_library']:
        command.append('--py-library')
    subprocess.run(command, check=True)


def test_checkout_crlf_committed_include(tmp_path):
    checkout = tmp_path / 'crlf checkout'
    (checkout / 'scripts').mkdir(parents=True)
    for script in ('gen_py_rules.py', 'stdlib_py.py'):
        shutil.copyfile(ROOT / 'scripts' / script, checkout / 'scripts' / script)
    package = checkout / 'tests/ffi/sqrt'
    shutil.copytree(ROOT / 'tests/ffi/sqrt', package)
    target = package / 'dune.inc'
    # Materialize the committed fixture exactly as a CRLF Git checkout would.
    content = (ROOT / 'tests/ffi/sqrt/dune.inc').read_text()
    crlf = content.replace('\n', '\r\n').encode('utf-8')
    target.write_bytes(crlf)
    command = [sys.executable, 'scripts/gen_py_rules.py', '--check', '--ppx', 'melppx',
               'tests/ffi/sqrt']
    subprocess.run(command, cwd=checkout, check=True)
    assert target.read_bytes() == crlf  # Checking must not rewrite the checkout.
    subprocess.run([arg for arg in command if arg != '--check'], cwd=checkout, check=True)
    assert target.read_text() == content
    subprocess.run(command, cwd=checkout, check=True)


def test_ppx_and_py_library(tmp_path):
    source(tmp_path, 'main.ml', 'let () = ()')
    plain = gen.generate(tmp_path)
    assert '-ppx' not in plain and 'lib/py' not in plain
    rules = gen.generate(tmp_path, ppx='melppx', py_library=True)
    assert '-ppx %{bin:melppx}' in rules
    assert '(target Py.py)' in rules and '(target Py.cmi)' in rules
    assert '(target py.cmj)' in rules
    with pytest.raises(ValueError, match='ppx must be melppx'):
        gen.generate(tmp_path, ppx='other')


@pytest.mark.parametrize('options', [[], ['--ppx', 'melppx'], ['--py-library'],
                                   ['--ppx', 'melppx', '--py-library']])
def test_stale_repair_command_roundtrip(tmp_path, options):
    package = tmp_path / "package with spaces and 'quotes'"
    package.mkdir()
    source(package, 'main.ml')
    command = [sys.executable, str(SCRIPT), str(package), *options]
    subprocess.run(command, check=True)
    target = package / 'dune.inc'
    expected = target.read_text()
    target.write_text(expected + '\n')
    result = subprocess.run(command + ['--check'], capture_output=True, text=True)
    repair = shlex.join([sys.executable, str(SCRIPT), *options, '--', str(package)])
    assert result.returncode == 1
    assert result.stderr == f'{target}: stale; run {repair}\n'
    # Execute the exact printed shell command, including its path quoting.
    subprocess.run(repair, shell=True, executable='/bin/sh', check=True)
    assert target.read_text() == expected
    subprocess.run(command + ['--check'], check=True)


@pytest.mark.parametrize('filename', ['py.ml', 'Py.ml', 'pY.ml', 'py.mli', 'Py.mli'])
def test_py_library_rejects_local_py_unit(tmp_path, filename):
    source(tmp_path, filename, 'val x : int\n' if filename.endswith('.mli') else 'let x = 1\n')
    command = [sys.executable, str(SCRIPT), str(tmp_path), '--py-library']
    target = tmp_path / 'dune.inc'
    for existing in (None, 'keep existing rules\n'):
        if existing is not None:
            target.write_text(existing)
        result = subprocess.run(command, capture_output=True, text=True)
        assert result.returncode == 1
        assert result.stderr == 'local Py unit conflicts with --py-library\n'
        if existing is None:
            assert not target.exists()
        else:
            assert target.read_text() == existing


@pytest.mark.parametrize('check_flag,package_name', [('--chec', 'example'),
                                                   ('--check', '--check')])
def test_stale_repair_uses_parsed_arguments(tmp_path, check_flag, package_name):
    package = tmp_path / package_name
    package.mkdir()
    source(package, 'main.ml')
    options = ['--ppx', 'melppx', '--py-library']
    repair_command = [sys.executable, str(SCRIPT), *options, '--', package_name]
    subprocess.run(repair_command, cwd=tmp_path, check=True)
    target = package / 'dune.inc'
    expected = target.read_text()
    target.write_text(expected + '\n')
    check_command = [sys.executable, str(SCRIPT), check_flag, *options, '--', package_name]
    result = subprocess.run(check_command, cwd=tmp_path, capture_output=True, text=True)
    repair = shlex.join(repair_command)
    assert result.returncode == 1
    assert result.stderr == f'{package_name}/dune.inc: stale; run {repair}\n'
    printed_command = result.stderr.rstrip().split(': stale; run ', 1)[1]
    subprocess.run(printed_command, cwd=tmp_path, shell=True, executable='/bin/sh', check=True)
    assert target.read_text() == expected
    subprocess.run(check_command, cwd=tmp_path, check=True)
