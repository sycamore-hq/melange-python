# SPDX-License-Identifier: MIT
"""Published collection artifacts, stack behavior, and consumer call metadata."""
import ast
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
UNITS = 'Array ArrayLabels Bytes BytesLabels String StringLabels List ListLabels Buffer StdLabels'.split()


@pytest.fixture(scope='module')
def dist():
    subprocess.run(['dune', 'build', '@stdlib-py/collections'], cwd=ROOT, check=True)
    return ROOT / '_build/default/stdlib-py/dist'


@pytest.mark.parametrize('unit', UNITS)
def test_standalone_import_and_artifacts(dist, unit):
    stem = unit[0].lower() + unit[1:]
    assert (dist / (stem + '.cmi')).is_file()
    assert (dist / '.melange-python-cmj' / (stem + '.cmj')).is_file()
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', f'import {unit}'], cwd=dist, env=env, check=True)


@pytest.mark.parametrize('unit', ['List', 'ListLabels'])
def test_large_lists_order_edges_and_default_recursion_limit(dist, unit):
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', f'''
import sys
before = sys.getrecursionlimit()
import {unit} as L
from melange_runtime.caml_exceptions import CamlError
seen = []
def f(i):
    seen.append(i)
    return i
xs = L.init(100000, f)
assert seen == list(range(100000))
assert L.length(xs) == 100000
for expected in range(100000):
    assert xs['hd'] == expected
    xs = xs['tl']
assert xs == 0
xs = L.rev(L.init(100000, lambda i: i))
for expected in reversed(range(100000)):
    assert xs['hd'] == expected
    xs = xs['tl']
assert xs == 0
assert L.init(0, f) == 0
assert len(seen) == 100000
try:
    L.init(-1, f)
except CamlError as exc:
    assert exc.value['MEL_EXN_ID'] == 'Invalid_argument'
    assert exc.value['_1'] == 'List.init'
else:
    raise AssertionError('negative init accepted')
assert len(seen) == 100000
assert sys.getrecursionlimit() == before
'''], cwd=dist, env=env, check=True)


def test_labelled_consumer_direct_calls(dist, tmp_path):
    source = '''let f fn xs = ListLabels.map ~f:fn xs
let g fn a = ArrayLabels.map ~f:fn a
let h s = StringLabels.sub s ~pos:0 ~len:1
let j b = BytesLabels.sub b ~pos:0 ~len:1
let k fn xs = StdLabels.List.map ~f:fn xs
'''
    (tmp_path / 'main.ml').write_text(source)
    env = dict(os.environ, MELANGELIB=str(dist))
    subprocess.run([str(ROOT / '_build/default/compiler/bin/melc_main.exe'),
                    '--target', 'python', '-o', 'Main.py', 'main.ml'],
                   cwd=tmp_path, env=env, check=True)
    tree = ast.parse((tmp_path / 'Main.py').read_text())
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    for unit, name in [('ListLabels','map'), ('ArrayLabels','map'),
                       ('StringLabels','sub'), ('BytesLabels','sub')]:
        assert any(isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Name)
                   and c.func.value.id == unit and c.func.attr == name for c in calls)
    assert not any(isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Name)
                   and c.func.value.id == 'curry' for c in calls)


def test_documented_stack_audit(dist):
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', '''
import List as L
import Array as A
import String as S
import Bytes as B
import Buffer
import sys
before = sys.getrecursionlimit()
ops = {
 'fold_right': lambda n: L.fold_right(lambda x,a:a,L.init(n,lambda i:i),0),
 'fold_right2': lambda n: L.fold_right2(lambda x,y,a:a,L.init(n,lambda i:i),L.init(n,lambda i:i),0),
 'combine': lambda n: L.combine(L.init(n,lambda i:i),L.init(n,lambda i:i)),
 'split': lambda n: L.split(L.init(n,lambda i:(i,i))),
 'split_map': lambda n: L.split_map(lambda i:(i,i),L.init(n,lambda i:i)),
 'remove_assoc': lambda n: L.remove_assoc(-1,L.init(n,lambda i:(i,i))),
 'remove_assq': lambda n: L.remove_assq(-1,L.init(n,lambda i:(i,i))),
 'flatten': lambda n: L.flatten(L.init(n,lambda i:{'hd':i,'tl':0})),
}
for name, fn in ops.items():
    fn(500)
    try:
        fn(1000)
    except RecursionError:
        pass
    else:
        raise AssertionError(name + ' audit changed: update documented limits')
for n, fails in [(100,False),(500,True)]:
    try:
        L.merge(lambda a,b:(a>b)-(a<b),L.init(n,lambda i:2*i),L.init(n,lambda i:2*i+1))
    except RecursionError:
        assert fails
    else:
        assert not fails
xs = L.init(10000,lambda i:10000-i)
assert L.length(L.map(lambda x:x,xs)) == 10000
assert L.length(L.append(xs,0)) == 10000
assert L.length(L.filter(lambda x:True,xs)) == 10000
assert L.hd(L.sort(lambda a,b:(a>b)-(a<b),xs)) == 1
a = A.init(10000,lambda i:10000-i)
A.stable_sort(lambda a,b:(a>b)-(a<b),a)
assert a[0] == 1 and L.length(A.to_list(a)) == 10000
assert len(A.of_list(xs)) == 10000
assert S.index_opt('a'*10000+'b',98) == 10000
assert len(S.concat('', L.init(10000,lambda i:'a'))) == 10000
assert B.index_opt(bytearray(b'a'*10000+b'b'),98) == 10000
assert len(B.concat(bytearray(), L.init(10000,lambda i:bytearray(b'a')))) == 10000
b = Buffer.create(1)
Buffer.add_string(b,'a'*10000)
assert Buffer.length(b) == 10000
assert sys.getrecursionlimit() == before
'''], cwd=dist, env=env, check=True)
