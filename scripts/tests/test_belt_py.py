# SPDX-License-Identifier: MIT
"""Belt's isolated signature build and the runnable M6 seed module."""
import importlib.util
import os
import shutil
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import belt_py as belt


def test_generator_and_signature_contracts(tmp_path):
    subprocess.run([sys.executable, 'scripts/belt_py.py', '--check'], cwd=ROOT, check=True)
    assert belt.generate() == (ROOT / 'belt-py/dune.inc').read_text()
    rules = belt.generate()
    assert rules.count('(sandbox always)') == len(belt.STEMS) * 2 - 1
    assert 'node_modules' not in rules
    assert '%{bin:melppx}' not in rules
    assert rules.count('%{exe:../compiler/bin/melppx.exe}') == len(belt.STEMS) * 2 - 1
    for stem in belt.STEMS:
        target = tmp_path / (stem + '.mli')
        belt.prepare(stem, 'mli', target)
        text = target.read_text()
        assert '[@u]' not in text
        if stem == 'belt_Array':
            assert "val copy : 'a t -> 'a t" in text
            assert "'a Js.undefined" in text
        if stem == 'belt':
            assert 'module List = Belt_List' in text
            assert 'module Map =' not in text
    # --check must detect drift, not merely exit successfully.
    spec = importlib.util.spec_from_file_location('belt_drift', ROOT / 'scripts/belt_py.py')
    drift = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drift)
    drift.ROOT = tmp_path
    (tmp_path / 'belt-py').mkdir()
    (tmp_path / 'belt-py/dune.inc').write_text('stale')
    drift.generate = lambda: rules
    old = sys.argv
    try:
        sys.argv = ['belt_py.py', '--check']
        with pytest.raises(SystemExit) as error:
            drift.main()
        assert error.value.code == 1
    finally:
        sys.argv = old


@pytest.fixture
def clean_build(tmp_path):
    build = tmp_path / 'build'
    try:
        yield build
    finally:
        shutil.rmtree(build, ignore_errors=True)


@pytest.mark.parametrize('mode', ['symlink', 'copy'])
def test_clean_parallel_build_and_import(clean_build, mode):
    build = clean_build
    # Upstream compiler/PPX executable bootstrap is serial; Belt starts empty.
    subprocess.run(['dune', 'build', '--build-dir', str(build), '-j1',
                    '--sandbox=' + mode, '--cache=disabled',
                    'compiler/bin/melc_main.exe', 'compiler/bin/melppx.exe',
                    '@compiler/project-libs'], cwd=ROOT, check=True, capture_output=True, text=True)
    result = subprocess.run(['dune', 'build', '--build-dir', str(build), '--sandbox=' + mode,
                    '--cache=disabled', '-j8', '@belt-py/default',
                    '@@belt-py/dist/default', '@belt-py/cmi', '@belt-py/py'], cwd=ROOT,
                   capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    dist = build / 'default/belt-py/dist'
    for stem in belt.STEMS:
        assert (dist / (stem + '.cmi')).is_file()
    assert (dist / '.melange-python-cmj/belt_Range.cmj').is_file()
    environment = os.environ.copy()
    environment.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', '''import Belt_Range as R
import sys
limit = sys.getrecursionlimit()
seen = []
R.forEach(2, 5, seen.append)
assert seen == [2, 3, 4, 5]
seen.clear()
R.forEach(1, 3000, seen.append)
assert seen == list(range(1, 3001))
assert R.every(1, 30, lambda i: i > 0)
# NAT-819 preserves the Boolean right operand as a self-tail position.
assert R.every(1, 3000, lambda i: i > 0)
assert R.some(1, 9, lambda i: i == 7)
assert R.everyBy(1, 9, 2, lambda i: i % 2 == 1)
assert not R.someBy(1, 9, 0, lambda _: True)
assert sys.getrecursionlimit() == limit
'''], cwd=dist, env=environment, check=True)


def test_gap_report_matches_compiler_and_parsed_externals(tmp_path):
    subprocess.run(['dune', 'build', '@belt-py/cmi', '@belt-py/py',
                    'compiler/bin/melppx.exe'], cwd=ROOT, check=True)
    scanner = tmp_path / 'scan.ml'
    scanner.write_text((ROOT / 'scripts/stdlib_primitives.ml').read_text())
    subprocess.run(['ocamlc', '-I', '+compiler-libs', 'ocamlcommon.cma',
                    '-o', str(tmp_path / 'scan'), str(scanner)], check=True)
    report = (ROOT / 'belt-py/GAPS.md').read_text()
    import re
    documented = {unit: set(re.findall(r'`([^`]+)`', symbols))
                  for unit, symbols in re.findall(r'^\| (\w+) \| (.*?) \|$', report, re.M)}
    # The compiler runs PPX through sh: provide only sh, never host melppx.
    ppx_path = tmp_path / 'ppx-path'
    ppx_path.mkdir()
    (ppx_path / 'sh').symlink_to(shutil.which('sh'))
    assert shutil.which('melppx', path=str(ppx_path)) is None
    errors = {'belt_List': 'mel.config', 'belt_Array': 'mel.set',
              'belt_Int': 'mel.as', 'belt_Float': 'Pjs_call',
              'belt_Id': 'primitive type must take a single argument'}
    for stem in belt.STEMS:
        unit = stem[0].upper() + stem[1:]
        symbols = set()
        for ext in ('ml', 'mli') if stem != 'js' else ('mli',):
            path = tmp_path / (stem + '.' + ext)
            belt.prepare(stem, ext, path)
            symbols.update(subprocess.check_output([str(tmp_path / 'scan'), str(path)], text=True).splitlines())
        assert documented[unit] == symbols
        if stem == 'js':
            continue
        shutil.copyfile(ROOT / '_build/default/belt-py/dist' / (stem + '.cmi'),
                        tmp_path / (unit + '.cmi'))
        result = subprocess.run(
            [str(ROOT / '_build/default/compiler/bin/melc_main.exe'), '--target', 'python',
             '-ppx', str(ROOT / '_build/default/compiler/bin/melppx.exe'), '-nostdlib', '-nopervasives', '-no-alias-deps',
             '-open', 'Stdlib', '-w', '-9-49-106', '-unsafe',
             '-I', str(ROOT / '_build/default/stdlib-py/dist'),
             '-I', str(ROOT / '_build/default/belt-py/dist'),
             '-I', str(tmp_path), '-o', str(tmp_path / (unit + '.py')),
             str(tmp_path / (stem + '.ml'))], cwd=tmp_path,
            env=dict(os.environ, MELANGELIB='', PATH=str(tmp_path / 'ppx-path')),
            capture_output=True, text=True)
        if stem in errors:
            assert result.returncode != 0 and errors[stem] in result.stderr, result.stderr
        else:
            assert result.returncode == 0, result.stderr
