# SPDX-License-Identifier: MIT
"""Container publication, exact native random mixing, and sequential limits."""
import os
import re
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


@pytest.mark.parametrize('primary,fallback,expected', [
    (None, None, False), ('R', None, True), ('b,R', None, True),
    ('b', None, False), (None, 'R', True), ('', 'R', False),
    ('b', 'R', False), ('r', None, False), ('0R', None, True),
])
def test_hashtbl_startup_flags_native(dist, tmp_path, primary, fallback, expected):
    env = dict(os.environ)
    for name, value in [('OCAMLRUNPARAM', primary), ('CAMLRUNPARAM', fallback)]:
        env.pop(name, None)
        if value is not None:
            env[name] = value
    env.pop('PYTHONPATH', None)
    source = tmp_path/'flags.ml'
    source.write_text('let () = print_endline (string_of_bool (Hashtbl.is_randomized ()))')
    subprocess.run(['ocamlc', '-o', str(tmp_path/'flags'), str(source)], check=True)
    native = subprocess.check_output([str(tmp_path/'flags')], env=env, text=True)
    python = subprocess.check_output([sys.executable, '-c',
        'import Hashtbl; print(str(Hashtbl.is_randomized(None)).lower())'],
        cwd=dist, env=env, text=True)
    assert python == native == str(expected).lower()+'\n'


def test_compiled_random_ranges_and_nativeint(dist, tmp_path):
    # Native oracle explicitly selects the 32-bit branch of OCaml 5.3
    # Random.nativebits/nativeint/nativeint_in_range on this 64-bit host.
    code = '''
let out x = print_endline (Int64.to_string x)
let nativebits s = Random.State.nativebits s
let nativeint s n = Random.State.nativeint s n
let nativeint_in_range s ~min ~max = Random.State.nativeint_in_range s ~min ~max
let top_nativebits () = Random.nativebits ()
let top_nativeint n = Random.nativeint n
let top_nativeint_in_range ~min ~max = Random.nativeint_in_range ~min ~max
let invalid f = try ignore (f ()); failwith "accepted invalid range" with Invalid_argument _ -> print_endline "invalid"
let () =
  let s = Random.State.make [|1;2;3|] in
  let neg = ref false and pos = ref false in
  for _ = 1 to 32 do
    let c = Random.State.copy s in
    let x = Int64.of_nativeint (nativebits s) in
    assert (x = Int64.of_int32 (Random.State.bits32 c));
    if x < 0L then neg := true else pos := true;
    out x
  done;
  assert (!neg && !pos);
  for _ = 1 to 12 do
    out (Int64.of_int (Random.State.int_in_range s ~min:(-123) ~max:456));
    out (Int64.of_int32 (Random.State.int32_in_range s ~min:(-2000000000l) ~max:2000000000l));
    out (Random.State.int64_in_range s ~min:(-5000000000000L) ~max:5000000000000L);
    out (Int64.of_nativeint (nativeint s 100003n));
    out (Int64.of_nativeint (nativeint_in_range s ~min:(-2000000000n) ~max:2000000000n))
  done;
  invalid (fun () -> Random.State.int_in_range s ~min:5 ~max:4);
  invalid (fun () -> Random.State.int32_in_range s ~min:5l ~max:4l);
  invalid (fun () -> Random.State.int64_in_range s ~min:5L ~max:4L);
  invalid (fun () -> nativeint_in_range s ~min:5n ~max:4n);
  invalid (fun () -> nativeint s 0n);
  assert (Random.State.int_in_range s ~min:5 ~max:5 = 5);
  Random.init 123;
  for _ = 1 to 12 do
    out (Int64.of_int (Random.int_in_range ~min:(-100) ~max:100));
    out (Int64.of_int32 (Random.int32_in_range ~min:(-5l) ~max:5l));
    out (Random.int64_in_range ~min:(-5L) ~max:5L);
    out (Int64.of_nativeint (top_nativebits ()));
    out (Int64.of_nativeint (top_nativeint 100003n));
    out (Int64.of_nativeint (top_nativeint_in_range ~min:(-2000000000n) ~max:2000000000n))
  done;
  invalid (fun () -> Random.int_in_range ~min:5 ~max:4);
  invalid (fun () -> Random.int32_in_range ~min:5l ~max:4l);
  invalid (fun () -> Random.int64_in_range ~min:5L ~max:4L);
  invalid (fun () -> top_nativeint_in_range ~min:5n ~max:4n)
'''
    native = code.replace('Random.State.nativebits s', 'Nativeint.of_int32 (Random.State.bits32 s)')
    native = native.replace('Random.State.nativeint s n', 'Nativeint.of_int32 (Random.State.int32 s (Nativeint.to_int32 n))')
    native = native.replace('Random.State.nativeint_in_range s ~min ~max', 'Nativeint.of_int32 (Random.State.int32_in_range s ~min:(Nativeint.to_int32 min) ~max:(Nativeint.to_int32 max))')
    native = native.replace('Random.nativebits ()', 'Nativeint.of_int32 (Random.bits32 ())')
    native = native.replace('Random.nativeint n', 'Nativeint.of_int32 (Random.int32 (Nativeint.to_int32 n))')
    native = native.replace('Random.nativeint_in_range ~min ~max', 'Nativeint.of_int32 (Random.int32_in_range ~min:(Nativeint.to_int32 min) ~max:(Nativeint.to_int32 max))')
    (tmp_path/'oracle.ml').write_text(native)
    subprocess.run(['ocamlc', '-o', 'oracle', 'oracle.ml'], cwd=tmp_path, check=True)
    expected = subprocess.check_output([str(tmp_path/'oracle')], text=True)
    (tmp_path/'main.ml').write_text(code)
    subprocess.run([str(ROOT/'_build/default/compiler/bin/melc_main.exe'),
                    '--target', 'python', '-I', str(dist), '-o', 'Main.py', 'main.ml'],
                   cwd=tmp_path, env=dict(os.environ, MELANGELIB=str(dist)), check=True)
    assert run(dist, f'import runpy; runpy.run_path({str(tmp_path / "Main.py")!r})') == expected


def compile_consumer(dist, tmp_path, code, target='python'):
    (tmp_path/'main.ml').write_text(code)
    return subprocess.run([str(ROOT/'_build/default/compiler/bin/melc_main.exe'),
        '--target', target, '-I', str(dist), '-o', 'Main.'+('py' if target=='python' else 'js'),
        'main.ml'], cwd=tmp_path, env=dict(os.environ, MELANGELIB=str(dist)),
        text=True, capture_output=True)


def test_direct_nativeint_literals_patterns_and_random(dist, tmp_path):
    code = '''
let ten = 10n
let lower = -2147483648n
let upper = 2147483647n
let sample () = Random.nativeint 10n
let invalid () = Random.nativeint 0n
let reversed s = Random.State.nativeint_in_range s ~min:5n ~max:4n
let classify x = match x with
  | 10n -> 1 | -2147483648n -> 2 | 2147483647n -> 3
  | 0xffffffffn -> 4 | _ -> 0
let identity x = x
let () =
  assert (Int64.of_nativeint ten = 10L);
  assert (Int64.of_nativeint lower = -2147483648L);
  assert (Int64.of_nativeint upper = 2147483647L);
  assert (Int64.of_nativeint 10n = 10L);
  assert (Int64.of_nativeint (-2147483648n) = -2147483648L);
  assert (Int64.of_nativeint 2147483647n = 2147483647L);
  assert (Int64.of_nativeint 0xffffffffn = -1L);
  assert (Int64.of_nativeint (-0xffffffffn) = 1L);
  assert (Int64.of_nativeint (identity 0x80000000n) = -2147483648L);
  assert (classify 10n = 1 && classify (-2147483648n) = 2
          && classify 2147483647n = 3 && classify (-1n) = 4);
  let x = Int64.of_nativeint (sample ()) in assert (x >= 0L && x < 10L);
  (try ignore (invalid ()); assert false with Invalid_argument _ -> ());
  let s = Random.State.make [|1;2;3|] in
  (try ignore (reversed s); assert false with Invalid_argument _ -> ());
  assert (Int64.of_nativeint (Random.State.nativeint s 1n) = 0L);
  assert (Int64.of_nativeint (Random.nativeint_in_range ~min:5n ~max:5n) = 5L);
  print_endline "direct nativeint literals passed"
'''
    result = compile_consumer(dist, tmp_path, code)
    assert result.returncode == 0, result.stderr
    assert run(dist, f'import runpy; runpy.run_path({str(tmp_path/"Main.py")!r})') == 'direct nativeint literals passed\n'


@pytest.mark.parametrize('literal', ['2147483648', '-2147483649', '4294967295', '0x1_0000_0000'])
@pytest.mark.parametrize('context', ['let value = {}', 'let id x = x\nlet value = id {}',
                                      'let classify x = match x with {} -> true | _ -> false'])
def test_nativeint_literal_overflow_rejected(dist, tmp_path, literal, context):
    # Apply the same 32-bit parsing policy in expressions, patterns, and local
    # application arguments (the latter previously escaped invariant traversal).
    result = compile_consumer(dist, tmp_path, context.format(literal+'n'))
    assert result.returncode != 0, result.stdout
    assert 'Nativeint literal exceeds the signed 32-bit Python target range.' in result.stderr



@pytest.mark.parametrize('code', ['let value = 10n',
    'let classify x = match x with 10n -> true | _ -> false',
    'let sample () = Random.nativeint 10n'])
def test_js_nativeint_suffix_diagnostic_preserved(dist, tmp_path, code):
    result = compile_consumer(dist, tmp_path, code, target='js')
    assert result.returncode != 0
    assert "The `n' suffix cannot be used." in ' '.join(result.stderr.split())


@pytest.mark.parametrize('suffix,source', [
    ('ml', 'let x = (0 [@tag 2147483648n])'),
    ('ml', 'let f = function (0 [@tag 2147483648n]) -> true | _ -> false'),
    ('ml', '[@@@tag 2147483648n]'),
    ('ml', 'type t = int [@@tag 2147483648n]'),
    ('ml', 'type t = (int [@tag 2147483648n])'),
    ('mli', 'val x : int [@@tag 2147483648n]'),
    ('mli', '[@@@tag 2147483648n]'),
    ('mli', 'type t = int [@@tag 2147483648n]'),
])
def test_nativeint_overflow_attribute_payload_location(dist, tmp_path, suffix, source):
    name = 'main.'+suffix
    (tmp_path/name).write_text(source+'\n')
    output = 'Main.py' if suffix == 'ml' else 'Main.cmi'
    result = subprocess.run([str(ROOT/'_build/default/compiler/bin/melc_main.exe'),
        '--target', 'python', '-I', str(dist), '-o', output, name], cwd=tmp_path,
        env=dict(os.environ, MELANGELIB=str(dist), OCAML_COLOR='never'),
        text=True, capture_output=True)
    assert result.returncode == 2, result.stderr
    start = source.index('2147483648n')
    diagnostic = re.sub(r'\x1b\[[0-9;]*m', '', result.stderr)
    assert f'File "{name}", line 1, characters {start}-{start+11}:' in diagnostic
    assert 'Nativeint literal exceeds the signed 32-bit Python target range.' in result.stderr
    assert 'internal error' not in result.stderr
    assert 'Failure("Int32.of_string")' not in result.stderr


@pytest.mark.parametrize('source', [
    'let x = (0 [@tag 2147483648n])',
    'let f = function (0 [@tag 2147483648n]) -> true | _ -> false',
])
def test_js_ignored_attribute_payload_unchanged(dist, tmp_path, source):
    result = compile_consumer(dist, tmp_path, source, target='js')
    assert result.returncode == 0, result.stderr
