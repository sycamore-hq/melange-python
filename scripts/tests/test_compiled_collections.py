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


# Every public List operation is exercised on an input of n elements. Searches
# reach the last element; predicates/membership/equality traverse the full input.
LIST_STACK_OPS = {
    'length': 'L.length(xs)',
    'compare_lengths': 'L.compare_lengths(xs, xs)',
    'compare_length_with': 'L.compare_length_with(xs, n)',
    'is_empty': 'L.is_empty(xs)',
    'cons': 'L.cons(-1, xs)', 'singleton': 'L.singleton(xs)',
    'hd': 'L.hd(xs)', 'tl': 'L.tl(xs)',
    'nth': 'L.nth(xs, n-1)', 'nth_opt': 'L.nth_opt(xs, n-1)',
    'rev': 'L.rev(xs)', 'init': 'L.init(n, identity)',
    'append': 'L.append(xs, xs)', 'rev_append': 'L.rev_append(xs, xs)',
    'concat': 'L.concat(nested)', 'flatten': 'L.flatten(nested)',
    'equal': 'L.equal(eq, xs, xs)', 'compare': 'L.compare(cmp, xs, xs)',
    'iter': 'L.iter_(identity, xs)', 'iteri': 'L.iteri(lambda i,x: None, xs)',
    'map': 'L.map(identity, xs)', 'mapi': 'L.mapi(lambda i,x: x, xs)',
    'rev_map': 'L.rev_map(identity, xs)',
    'filter_map': 'L.filter_map(O.some, xs)',
    'filter_mapi': 'L.filter_mapi(lambda i,x: O.some(x), xs)',
    'concat_map': 'L.concat_map(L.singleton, xs)',
    'fold_left_map': 'L.fold_left_map(lambda a,x: (a+x,x), 0, xs)',
    'fold_left': 'L.fold_left(lambda a,x: a+x, 0, xs)',
    'fold_right': 'L.fold_right(lambda x,a: a+x, xs, 0)',
    'iter2': 'L.iter2(lambda x,y: None, xs, xs)',
    'map2': 'L.map2(lambda x,y: x, xs, xs)',
    'rev_map2': 'L.rev_map2(lambda x,y: x, xs, xs)',
    'fold_left2': 'L.fold_left2(lambda a,x,y: a+x, 0, xs, xs)',
    'fold_right2': 'L.fold_right2(lambda x,y,a: a+x, xs, xs, 0)',
    'for_all': 'L.for_all(lambda x: True, xs)',
    'exists': 'L.exists(lambda x: False, xs)',
    'for_all2': 'L.for_all2(lambda x,y: True, xs, xs)',
    'exists2': 'L.exists2(lambda x,y: False, xs, xs)',
    'mem': 'L.mem(-1, xs)', 'memq': 'L.memq(-1, xs)',
    'find': 'L.find(last, xs)', 'find_opt': 'L.find_opt(last, xs)',
    'find_index': 'L.find_index(last)(xs)',
    'find_map': 'L.find_map(lambda x: O.some(x) if last(x) else O.none(), xs)',
    'find_mapi': 'L.find_mapi(lambda i,x: O.some(x) if last(x) else O.none())(xs)',
    'filter': 'L.filter(lambda x: True, xs)',
    'find_all': 'L.find_all(lambda x: True, xs)',
    'filteri': 'L.filteri(lambda i,x: True, xs)',
    'take': 'L.take(n, xs)', 'drop': 'L.drop(n, xs)',
    'take_while': 'L.take_while(lambda x: True, xs)',
    'drop_while': 'L.drop_while(lambda x: True, xs)',
    'partition': 'L.partition(lambda x: x % 2 == 0, xs)',
    'partition_map': 'L.partition_map(lambda x: Either.left(x) if x % 2 == 0 else Either.right(x), xs)',
    'assoc': 'L.assoc(n-1, pairs)', 'assoc_opt': 'L.assoc_opt(n-1, pairs)',
    'assq': 'L.assq(key, pairs)', 'assq_opt': 'L.assq_opt(key, pairs)',
    'mem_assoc': 'L.mem_assoc(-1, pairs)', 'mem_assq': 'L.mem_assq(-1, pairs)',
    'remove_assoc': 'L.remove_assoc(-1, pairs)',
    'remove_assq': 'L.remove_assq(-1, pairs)',
    'split': 'L.split(pairs)', 'split_map': 'L.split_map(lambda x: (x,x), xs)',
    'combine': 'L.combine(xs, xs)',
    'sort': 'L.sort(cmp, descending)',
    'stable_sort': 'L.stable_sort(cmp, descending)',
    'fast_sort': 'L.fast_sort(cmp, descending)',
    'sort_uniq': 'L.sort_uniq(cmp, descending)',
    'merge': 'L.merge(cmp, evens, odds)',
    'to_seq': 'consume(L.to_seq(xs))', 'of_seq': 'L.of_seq(L.to_seq(xs))',
}


LIST_STACK_LIMITED = set('''
concat flatten equal concat_map fold_right fold_right2 for_all exists for_all2
exists2 mem memq mem_assoc mem_assq remove_assoc remove_assq split split_map
combine merge
'''.split())


@pytest.mark.parametrize('unit', ['List', 'ListLabels'])
def test_documented_list_stack_audit(dist, unit):
    import re
    public = set(re.findall(r'^val (\w+)\s*:',
                            (ROOT / 'compiler/jscomp/stdlib/list.mli').read_text(), re.M))
    assert set(LIST_STACK_OPS) == public
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', f'''
import {unit} as L
import Either, Seq
from melange_runtime import caml_option as O
import sys
before = sys.getrecursionlimit()
def identity(x): return x
def eq(x,y): return x == y
def cmp(x,y): return (x>y)-(x<y)
def consume(seq):
    Seq.iter_(lambda x: None, seq)
for n in (100, 3000):
    xs = L.init(n, identity)
    descending = L.rev(xs)
    pairs = L.map(lambda x: (x,x), xs)
    nested = L.map(L.singleton, xs)
    evens = L.init(n, lambda i: 2*i)
    odds = L.init(n, lambda i: 2*i+1)
    key = L.nth(xs, n-1)  # physical identity for assq/assq_opt
    def last(x): return x == n-1
    for name, expression in {LIST_STACK_OPS!r}.items():
        try:
            eval(expression)
        except RecursionError:
            assert n == 3000 and name in {LIST_STACK_LIMITED!r}, (name, n, 'unexpected overflow')
        else:
            assert n == 100 or name not in {LIST_STACK_LIMITED!r}, (name, n, 'update documented limit')
# Large lists can complete when the short-circuit result is at the head.
assert L.mem(0, xs) and L.memq(L.hd(xs), xs)
assert L.mem_assoc(0, pairs) and L.mem_assq(L.hd(xs), pairs)
assert not L.for_all(lambda x: False, xs)
assert not L.for_all2(lambda x,y: False, xs, xs)
assert L.exists(lambda x: True, xs)
assert L.exists2(lambda x,y: True, xs, xs)
assert not L.equal(lambda x,y: False, xs, xs)
assert sys.getrecursionlimit() == before
'''], cwd=dist, env=env, check=True)


# Explicit probes bound the scope of the non-List audit; no claim is made for
# unlisted APIs, channel I/O, arbitrary callbacks or composed sequence producers.
ARRAY_STACK_OPS = {
    'init': 'A.init(n, identity)', 'copy': 'A.copy(a)',
    'sub': 'A.sub(a, 0, n)', 'fill': 'A.fill(list(a), 0, n, 0)',
    'blit': 'A.blit(a, 0, list(a), 0, n)',
    'append': 'A.append(a, a)', 'concat': 'A.concat(nested)',
    'iter': 'A.iter_(identity, a)', 'iteri': 'A.iteri(lambda i,x: None, a)',
    'iter2': 'A.iter2(lambda x,y: None, a, a)',
    'map': 'A.map(identity, a)', 'mapi': 'A.mapi(lambda i,x: x, a)',
    'map2': 'A.map2(lambda x,y: x, a, a)',
    'map_inplace': 'A.map_inplace(identity, list(a))',
    'mapi_inplace': 'A.mapi_inplace(lambda i,x: x, list(a))',
    'fold_left': 'A.fold_left(lambda a,x: a+x, 0, a)',
    'fold_right': 'A.fold_right(lambda x,a: a+x, a, 0)',
    'fold_left_map': 'A.fold_left_map(lambda a,x: (a+x,x), 0, a)',
    'equal': 'A.equal(eq, a, a)', 'compare': 'A.compare(cmp, a, a)',
    'exists': 'A.exists(lambda x: False, a)',
    'exists2': 'A.exists2(lambda x,y: False, a, a)',
    'for_all': 'A.for_all(lambda x: True, a)',
    'for_all2': 'A.for_all2(lambda x,y: True, a, a)',
    'mem': 'A.mem(-1, a)', 'memq': 'A.memq(-1, a)',
    'find_opt': 'A.find_opt(last, a)', 'find_index': 'call(A.find_index, last, a)',
    'find_map': 'A.find_map(lambda x: O.some(x) if last(x) else O.none(), a)',
    'find_mapi': 'call(A.find_mapi, lambda i,x: O.some(x) if last(x) else O.none(), a)',
    'split': 'A.split(pairs)', 'combine': 'A.combine(a, a)',
    'sort': 'check_sort(A.sort, a)',
    'stable_sort': 'check_sort(A.stable_sort, a)',
    'fast_sort': 'check_sort(A.fast_sort, a)',
    'to_list': 'A.to_list(a)', 'of_list': 'A.of_list(xs)',
    'to_seq': 'consume(A.to_seq(a))', 'to_seqi': 'consume(A.to_seqi(a))',
    'of_seq': 'A.of_seq(L.to_seq(xs))',
}
TEXT_STACK_OPS = {
    'make': 'T.make(n, 97)', 'init': 'T.init(n, lambda i: 97)',
    'sub': 'T.sub(s, 0, n)', 'cat': 'T.cat(s, s)',
    'concat': 'T.concat(empty, pieces)',
    'iter': 'T.iter_(identity, s)', 'iteri': 'T.iteri(lambda i,x: None, s)',
    'map': 'T.map(identity, s)', 'mapi': 'T.mapi(lambda i,x: x, s)',
    'fold_left': 'T.fold_left(lambda a,x: a+x, 0, s)',
    'fold_right': 'T.fold_right(lambda x,a: a+x, s, 0)',
    'exists': 'T.exists(lambda x: False, s)', 'for_all': 'T.for_all(lambda x: True, s)',
    'trim': 'T.trim(blank)', 'escaped': 'T.escaped(escaped)',
    'uppercase_ascii': 'T.uppercase_ascii(s)', 'lowercase_ascii': 'T.lowercase_ascii(s)',
    'capitalize_ascii': 'T.capitalize_ascii(s)', 'uncapitalize_ascii': 'T.uncapitalize_ascii(s)',
    'starts_with': 'T.starts_with(s, s)', 'ends_with': 'T.ends_with(s, s)',
    'index': 'T.index(forward, 98)', 'index_opt': 'T.index_opt(forward, 98)',
    'index_from': 'T.index_from(forward, 0, 98)',
    'index_from_opt': 'T.index_from_opt(forward, 0, 98)',
    'rindex': 'T.rindex(backward, 98)', 'rindex_opt': 'T.rindex_opt(backward, 98)',
    'rindex_from': 'T.rindex_from(backward, n, 98)',
    'rindex_from_opt': 'T.rindex_from_opt(backward, n, 98)',
    'contains': 'T.contains(s, 98)', 'contains_from': 'T.contains_from(s, 0, 98)',
    'rcontains_from': 'T.rcontains_from(s, n-1, 98)',
    'split_on_char': 'T.split_on_char(97, s)',
    'compare': 'T.compare(s, s)',
    'to_seq': 'consume(T.to_seq(s))', 'to_seqi': 'consume(T.to_seqi(s))',
    'of_seq': 'T.of_seq(L.to_seq(L.init(n, lambda i: 97)))',
    'is_valid_utf_8': 'T.is_valid_utf_8(s)',
    'is_valid_utf_16be': 'T.is_valid_utf_16be(s)',
    'is_valid_utf_16le': 'T.is_valid_utf_16le(s)',
}
BUFFER_STACK_OPS = {
    'create': 'B.create(n)', 'length': 'B.length(b)', 'contents': 'B.contents(b)',
    'to_bytes': 'B.to_bytes(b)', 'sub': 'B.sub(b, 0, n)',
    'blit': 'B.blit(b, 0, bytearray(n), 0, n)', 'nth': 'B.nth(b, n-1)',
    'add_char': '[B.add_char(B.create(0), 97) for _ in range(n)]',
    'add_string': 'B.add_string(B.create(0), s)',
    'add_bytes': 'B.add_bytes(B.create(0), bytearray(s.encode()))',
    'add_substring': 'B.add_substring(B.create(0), s, 0, n)',
    'add_subbytes': 'B.add_subbytes(B.create(0), bytearray(s.encode()), 0, n)',
    'add_buffer': 'B.add_buffer(B.create(0), b)',
    'add_substitute': 'B.add_substitute(B.create(0), lambda x: x, "$x " * n)',
    'to_seq': 'consume(B.to_seq(b))', 'to_seqi': 'consume(B.to_seqi(b))',
    'of_seq': 'B.of_seq(L.to_seq(L.init(n, lambda i: 97)))',
    'add_seq': 'B.add_seq(B.create(0), L.to_seq(L.init(n, lambda i: 97)))',
    'truncate': "check_buffer_length_change('truncate', n // 2)",
    'clear': "check_buffer_length_change('clear', 0)",
    'reset': "check_buffer_length_change('reset', 0)",
    'add_utf_8_uchar': '[B.add_utf_8_uchar(B.create(0), 0x1F600) for _ in range(n)]',
    'add_utf_16be_uchar': '[B.add_utf_16be_uchar(B.create(0), 0x1F600) for _ in range(n)]',
    'add_utf_16le_uchar': '[B.add_utf_16le_uchar(B.create(0), 0x1F600) for _ in range(n)]',
}


@pytest.mark.parametrize('unit', ['Array', 'ArrayLabels', 'Bytes', 'BytesLabels',
                                 'String', 'StringLabels', 'Buffer'])
def test_documented_other_collection_stack_audit(dist, unit):
    operations = dict(ARRAY_STACK_OPS if unit.startswith('Array') else
                  BUFFER_STACK_OPS if unit == 'Buffer' else TEXT_STACK_OPS)
    if unit.startswith('Bytes'):
        operations.update({
            'copy': 'T.copy(s)', 'to_string': 'T.to_string(s)',
            'of_string': "T.of_string('a' * n)",
            'fill': 'T.fill(s, 0, n, 97)',
            'blit': 'T.blit(s, 0, bytearray(n), 0, n)',
            'blit_string': "T.blit_string('a' * n, 0, bytearray(n), 0, n)",
            'extend': 'T.extend(s, 1, 1)', 'sub_string': 'T.sub_string(s, 0, n)',
        })
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', f'''
import {unit} as T
A = B = T
import List as L
import Seq
from melange_runtime import caml_option as O, curry
import sys
before = sys.getrecursionlimit()
n = 3000
def identity(x): return x
def eq(x,y): return x == y
def cmp(x,y): return (x>y)-(x<y)
def last(x): return x == n-1
def call(f, *args): return curry.app(f, list(args))
def consume(seq): Seq.iter_(lambda x: None, seq)
def check_sort(sorter, expected):
    result = list(reversed(expected))
    sorter(cmp, result)
    assert result == expected, sorter.__name__
def check_buffer_length_change(operation, target):
    assert B.length(b) == n, (operation, 'pre-call length')
    assert B.contents(b) == s, (operation, 'pre-call contents')
    if operation == 'truncate':
        B.truncate(b, target)
    else:
        getattr(B, operation)(b)
    assert B.length(b) == target, (operation, 'post-call length')
    assert B.contents(b) == s[:target], operation
xs = L.init(n, identity)
a = list(range(n))
pairs = [(x,x) for x in a]
nested = L.init(n, lambda i: [i])
s = 'a' * n
if {unit!r}.startswith('Bytes'):
    s = bytearray(s.encode())
empty = s[:0]
blank = (' ' * n) if isinstance(s, str) else bytearray(b' ' * n)
escaped = ('\\\\' * n) if isinstance(s, str) else bytearray(b'\\\\' * n)
forward = s + ('b' if isinstance(s, str) else bytearray(b'b'))
backward = ('b' if isinstance(s, str) else bytearray(b'b')) + s
pieces = L.init(n, lambda i: s[:1])
for name, expression in {operations!r}.items():
    if {unit!r} == 'Buffer':
        # Every probe receives fresh 3,000-byte contents, including reset
        # after clear; mutation cannot weaken a later probe's precondition.
        b = B.create(0)
        B.add_string(b, s)
        assert B.length(b) == n, name
    try:
        eval(expression)
    except RecursionError as exc:
        raise AssertionError(({unit!r}, name, n, 'update stack audit')) from exc
assert sys.getrecursionlimit() == before
'''], cwd=dist, env=env, check=True)


@pytest.mark.parametrize('unit', ['List', 'ListLabels', 'Array', 'ArrayLabels',
                                 'String', 'StringLabels', 'Bytes', 'BytesLabels'])
def test_large_collection_results(dist, unit):
    """Check full results independently of the 3,000-element stack census."""
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', f'''
import sys
before = sys.getrecursionlimit()
import {unit} as T
import List as L

def cmp(x, y): return (x > y) - (x < y)
def values(xs):
    result = []
    while xs:
        result.append(xs['hd'])
        xs = xs['tl']
    assert xs == 0
    return result

n = 10000
expected = list(range(1, n + 1))
xs = L.init(n, lambda i: n - i)
if {unit!r}.startswith('List'):
    descending = expected[::-1]
    mapped = T.map(lambda x: x + 1, xs)
    assert T.length(mapped) == n
    assert values(mapped) == [x + 1 for x in descending]
    filtered = T.filter(lambda x: x % 2 == 0, xs)
    assert T.length(filtered) == n // 2
    assert values(filtered) == [x for x in descending if x % 2 == 0]
    appended = T.append(xs, xs)
    assert T.length(appended) == 2 * n
    assert values(appended) == descending + descending
    for name in ('sort', 'stable_sort', 'fast_sort'):
        result = getattr(T, name)(cmp, xs)
        assert T.length(result) == n, name
        assert values(result) == expected, name
elif {unit!r}.startswith('Array'):
    for name in ('sort', 'stable_sort', 'fast_sort'):
        a = T.init(n, lambda i: n - i)
        getattr(T, name)(cmp, a)
        assert len(a) == n and a[0] == 1 and a[-1] == n, name
        assert a == expected, name
    # Both conversion directions preserve every value and order.
    assert values(T.to_list(expected)) == expected
    assert T.of_list(xs) == expected[::-1]
else:
    s = 'a' * n
    if {unit!r}.startswith('Bytes'):
        s = bytearray(s.encode())
    forward = s + ('b' if isinstance(s, str) else bytearray(b'b'))
    backward = ('b' if isinstance(s, str) else bytearray(b'b')) + s
    assert T.index_opt(forward, 98) == n
    assert T.rindex_opt(backward, 98) == 0
    pieces = L.init(n, lambda i: s[:1])
    assert T.concat(s[:0], pieces) == s
    assert T.concat(s[:1], pieces) == s[:1] * (2 * n - 1)
assert sys.getrecursionlimit() == before
'''], cwd=dist, env=env, check=True)
