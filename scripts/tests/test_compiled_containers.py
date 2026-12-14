# SPDX-License-Identifier: MIT
"""Container publication, exact native random mixing, and sequential limits."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
UNITS = 'Mutex Domain Random Hashtbl Map Set Queue Stack MoreLabels'.split()


@pytest.fixture(scope='module')
def dist():
    subprocess.run(['dune', 'build', '@stdlib-py/containers'], cwd=ROOT, check=True)
    return ROOT / '_build/default/stdlib-py/dist'


def run(dist, code):
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    result = subprocess.run([sys.executable, '-c', code], cwd=dist, env=env,
                            text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize('unit', UNITS)
def test_standalone_artifacts(dist, unit):
    stem = unit[0].lower() + unit[1:]
    assert (dist / (stem+'.cmi')).exists()
    assert (dist / '.melange-python-cmj' / (stem+'.cmj')).exists()
    run(dist, f'import {unit}')


def test_consumer_direct_calls(dist, tmp_path):
    (tmp_path / 'main.ml').write_text('''let h t = Hashtbl.find_opt t 1
let q t = Queue.add 1 t
let s t = Stack.push 1 t
let r t = Random.State.int t 10
let d k = Domain.DLS.get k
let p m = Mutex.protect m (fun () -> 1)
''')
    subprocess.run([str(ROOT/'_build/default/compiler/bin/melc_main.exe'),
                    '--target', 'python', '-I', str(dist), '-o', 'Main.py', 'main.ml'],
                   cwd=tmp_path, env=dict(os.environ, MELANGELIB=str(dist)), check=True)
    assert 'curry._' not in (tmp_path/'Main.py').read_text()


def test_domain_mutex_atomic_random(dist):
    assert run(dist, '''
import Domain as D, Mutex as M, Atomic as A, Random as R
from melange_runtime.caml_exceptions import CamlError
assert D.self_index(None) == 0 and D.is_main_domain(None)
assert D.recommended_domain_count(None) == 1
D.before_first_spawn(lambda: (_ for _ in ()).throw(AssertionError()))
key = None
def init(_):
    D.DLS.set_(key, 41)
    return 9
key = D.DLS.new_key(None, init)
assert D.DLS.get(key) == 41
D.DLS.set_(key, 42)
assert D.DLS.get(key) == 42
m = M.create(None)
assert M.try_lock(m) is True and M.try_lock(m) is False
M.unlock(m)
try:
    M.protect(m, lambda _: (_ for _ in ()).throw(ValueError('test')))
except CamlError:
    pass
assert M.try_lock(m)
M.unlock(m)
a = A.make(1)
assert A.fetch_and_add(a, 2) == 1 and A.get(a) == 3
assert A.compare_and_set(a, 3, 5) and A.exchange(a, 7) == 5
s = R.State.make([1,2,3])
for seed in ([], [0], [-1,-2147483648,2147483647]):
    R.State.full_init(s, seed)
    t = R.State.make(seed)
    assert [R.State.bits64(s) for _ in range(10)] == [R.State.bits64(t) for _ in range(10)]
assert R.State.make_self_init(None) is not None
assert R.State.of_binary_string(R.State.to_binary_string(s)) == s
D.at_exit(lambda _: print('exit callback'))
''') == 'exit callback\n'


def test_native_seed_digests(dist, tmp_path):
    # Digest.bytes oracle uses every byte including NUL and non-ASCII bytes.
    source = tmp_path/'digest.ml'
    source.write_text('let () = print_endline (Digest.to_hex (Digest.bytes (Bytes.init 256 Char.chr)))')
    subprocess.run(['ocamlc', '-o', str(tmp_path/'digest'), str(source)], check=True)
    expected = subprocess.check_output([str(tmp_path/'digest')], text=True)
    assert run(dist, '''from melange_runtime import caml_random, caml_string
print(caml_string.encode(caml_random.caml_random_seed_digest(bytes(range(256)))).hex())''') == expected


def test_stack_depth_probes(dist):
    # Balanced trees have logarithmic depth; queue/stack loops are self-tail.
    # Collision chains also exercise the tail-mod-cons copy lowering.
    run(dist, '''
import sys, Map, Set, Hashtbl, Queue, Stack
from melange_runtime import caml_module
before = sys.getrecursionlimit()
order = caml_module.make({"compare":"compare"}, ("compare",), (lambda a,b: (a>b)-(a<b),))
m = Map.Make(order)
s = Set.Make(order)
tree, values = m.empty, s.empty
for i in range(3000):
    tree = m.add(i, i, tree)
    values = s.add(i, values)
assert m.cardinal(tree) == 3000 and s.cardinal(values) == 3000
assert m.fold(lambda k,v,a: a+v, tree, 0) == 4498500
assert s.fold(lambda v,a: a+v, values, 0) == 4498500
q, st = Queue.create(None), Stack.create(None)
for i in range(3000):
    Queue.add(i, q)
    Stack.push(i, st)
assert Queue.length(Queue.copy(q)) == 3000
assert Stack.length(Stack.copy(st)) == 3000
assert Queue.fold(lambda a,v: a+v, 0, q) == 4498500
assert Stack.fold(lambda a,v: a+v, 0, st) == 4498500
h = Hashtbl.Make(caml_module.make({"equal":"equal", "hash":"hash"}, ("equal", "hash"), (lambda a,b: a==b, lambda _: 0)))
for count in (100, 3000):
    table = h.create(16)
    for i in range(count): h.add(table, i, i)
    assert h.length(table) == count
    assert h.find(table, 0) == 0
    assert h.length(h.copy(table)) == count
assert sys.getrecursionlimit() == before
''')
