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
    subprocess.run([sys.executable, 'scripts/gen_golden_dune.py', '--check'], cwd=ROOT, check=True)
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
            assert "'a option" in text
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
                    '@@compiler/project-libs'], cwd=ROOT, check=True, capture_output=True, text=True)
    result = subprocess.run(['dune', 'build', '--build-dir', str(build), '--sandbox=' + mode,
                    '--cache=disabled', '-j8', '@belt-py/default',
                    '@@belt-py/dist/default', '@belt-py/cmi', '@belt-py/py'], cwd=ROOT,
                   capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    dist = build / 'default/belt-py/dist'
    for stem in belt.STEMS:
        assert (dist / (stem + '.cmi')).is_file()
    for stem in belt.READY:
        assert (dist / (stem[0].upper() + stem[1:] + '.py')).is_file()
        assert (dist / '.melange-python-cmj' / (stem + '.cmj')).is_file()
    environment = os.environ.copy()
    environment.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', '''import Belt_Range as R
import Belt, Belt_List as L, Belt_Array as A, Belt_Option as O
import Belt_Int as I, Belt_Float as F, Belt_Id as Id
import Belt_SortArray as S, Belt_SortArrayInt as SI, Belt_SortArrayString as SS
from melange_runtime import caml_option as opt, belt as host
from melange_runtime import caml_module as M
def module(**fields):
    return M.make({k: k for k in fields}, tuple(fields), tuple(fields.values()))
assert Belt.List is L and Belt.SortArray is S
assert O.isNone(opt.NONE) and O.isSome(None)
for x in (None, opt.NONE, opt.some(1), opt.some(opt.NONE)):
    assert O.getUnsafe(opt.some(x)) == x
    assert O.getExn(opt.some(x)) == x
    assert O.map(opt.some(x), lambda v: v) == opt.some(x)
assert O.keep(1, lambda x: False) is opt.NONE
assert O.flatMap(1, lambda x: opt.NONE) is opt.NONE
assert O.getWithDefault(opt.NONE, 3) == 3
assert O.orElse(opt.NONE, 2) == 2
assert O.eq(1, 1, lambda a, b: a == b)
assert O.cmp(opt.NONE, 1, lambda a, b: a-b) == -1
assert type(I.toFloat(2)) is float and type(F.fromInt(2)) is float
for text, expected in [('12tail', 12), (' -12.9', -12), ('0x10', 0), ('+03e4', 3), ('2147483648', -2147483648)]:
    assert I.fromString(text) == expected
for text in ['', 'NaN', 'Infinity', 'x12']:
    assert I.fromString(text) is opt.NONE
assert F.fromString('NaN') is opt.NONE
assert F.fromString(' 1.25e2tail') == 125.0
assert F.fromString('-Infinity') == -float('inf')
assert I.fromFloat(4294967297.9) == 1 and F.toInt(-3.8) == -3
assert I.toString(-12) == '-12'
for v, expected in [(1.0, '1'), (-0.0, '0'), (1e-6, '0.000001'), (1e21, '1e+21'), (float('nan'), 'NaN')]:
    assert F.toString(v) == expected
u = A.makeUninitialized(3)
assert all(A.getUndefined(u, i) is opt.NONE for i in range(3))
assert all(A.getUndefined(A.makeUninitializedUnsafe(2), i) is opt.NONE for i in range(2))
assert A.getUndefined(u, -1) is opt.NONE and A.getUndefined(u, 3) is opt.NONE
assert A.getUndefined([None], 0) is None
assert A.get([opt.NONE], 0) == opt.some(opt.NONE)
for value in (opt.NONE, opt.some(opt.NONE), opt.some(opt.some(1)), None):
    assert A.getUndefined([value], 0) == opt.some(value)
    assert O.getUnsafe(A.getUndefined([value], 0)) == value
    assert A.get([value], 0) == A.getUndefined([value], 0)
assert A.get(u, 0) == opt.some(opt.NONE)
A.setUnsafe(u, 0, opt.NONE)
assert A.getUndefined(u, 0) == opt.some(opt.NONE)
assert A.getUndefined(A.copy(u), 1) is opt.NONE
assert set(Belt.__all__) == {'List', 'Array', 'Option', 'Int', 'Float', 'Id', 'Range', 'SortArray'}
assert Belt.SortArray.Int is SI and Belt.SortArray.String is SS
x = [3, 1, 2]
assert A.keep(x, lambda n: n > 1) == [3, 2]
assert A.slice(x, -2, 2) == [1, 2]
assert A.copy(x) == x and A.copy(x) is not x
calls = []
def choose(lo, hi):
    calls.append((lo, hi))
    return hi - 1
old = host.random.randrange
host.random.randrange = choose
try:
    A.shuffleInPlace(x)
finally:
    host.random.randrange = old
assert calls == [(0, 3), (1, 3), (2, 3)] and sorted(x) == [1, 2, 3]
assert A.shuffle([]) == []
xs = L.fromArray([3, 1, 2])
assert L.toArray(L.map(xs, lambda x: x+1)) == [4, 2, 3]
assert L.toArray(L.sort(xs, lambda a,b: a-b)) == [1, 2, 3]
S.stableSortInPlaceBy(x, lambda a,b: a-b)
assert x == [1, 2, 3]
assert SI.stableSort([3, 1, 2]) == [1, 2, 3]
assert SS.stableSort(['z', 'a']) == ['a', 'z']
for make in (Id.MakeComparable, Id.MakeComparableU):
    m = make(module(cmp=lambda a,b: a-b))
    assert Id.getCmpInternal(m.cmp)(1, 2) == -1
for make in (Id.MakeHashable, Id.MakeHashableU):
    m = make(module(hash=lambda x: x, eq=lambda a,b: a==b))
    assert Id.getHashInternal(M.get(m, "hash"))(3) == 3 and Id.getEqInternal(m.eq)(2, 2)
for make in (Id.comparable, Id.comparableU):
    assert Id.getCmpInternal(make(lambda a,b: a-b).cmp)(1, 2) == -1
for make in (Id.hashable, Id.hashableU):
    m = make(lambda x: x, lambda a,b: a==b)
    assert Id.getHashInternal(M.get(m, "hash"))(5) == 5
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
