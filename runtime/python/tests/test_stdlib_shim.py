# SPDX-License-Identifier: MIT
import math
import pytest
from melange_runtime.shim import Stdlib as s
from melange_runtime import curry, caml_exceptions
from melange_runtime.caml_block import Block


def node(h, t=0):
    return Block({'hd': h, 'tl': t}, tag=0, fields=('hd', 'tl'))


def test_values_conversions_and_arity():
    assert (s.max_int, s.min_int) == (2147483647, -2147483648)
    assert s.abs(s.min_int) == s.min_int
    assert curry._1(s.abs, -5) == 5
    assert s.fst((1, 2)) == 1 and s.snd((1, 2)) == 2
    assert s.string_of_int(0xffffffff) == '-1'
    assert s.string_of_bool(True) == 'true' and s.string_of_bool(False) == 'false'
    assert s.int_of_string('0xffffffff') == -1
    assert s.ignore(3) is None
    for name in s.__all__:
        fn = getattr(s, name)
        if callable(fn):
            assert fn._arity == (2 if name in ('min', 'max', 'append') else 1)
    assert curry._1(curry._1(s.min, 7), 3) == 3
    assert curry._2(s.append, 0, 0) == 0


@pytest.mark.parametrize('n,expected', [(1., '1.'), (-0., '-0.'), (math.nan, 'nan'),
    (math.inf, 'inf'), (-math.inf, '-inf'), (1.5, '1.5'), (1e20, '1e+20'),
    (1.234567890123456, '1.23456789012'), (1e-5, '1e-05')])
def test_float(n, expected):
    assert s.string_of_float(n) == expected


def test_exceptions():
    for fn, name in [(s.failwith, 'Failure'), (s.invalid_arg, 'Invalid_argument')]:
        with pytest.raises(caml_exceptions.CamlError) as error:
            curry._1(fn, 'message')
        assert error.value.value == {'MEL_EXN_ID': name, '_1': 'message'}
    assert s.Exit is caml_exceptions.nullary('Stdlib.Exit/1')
    with pytest.raises(caml_exceptions.CamlError):
        s.int_of_string('bad')


def test_append_stack_and_immutability():
    left = 0
    for i in range(10000):
        left = node(i, left)
    tail = node('tail')
    result = s.append(left, tail)
    cursor, original = result, left
    for i in reversed(range(10000)):
        assert cursor is not original
        assert cursor['hd'] == original['hd'] == i
        cursor, original = cursor['tl'], original['tl']
    assert cursor is tail and original == 0
    assert s.append(0, tail) is tail


@pytest.mark.parametrize('a,b', [(3, 7), (False, True), (1.5, 2.5), ('a', 'z'),
    ('\udcff', '\U00010000'), ((1, 2), (1, 3))])
def test_order(a, b):
    # Bytewise strings order FF after F0, unlike Python's Unicode ordering.
    reverse = isinstance(a, str) and a.startswith('\udcff')
    lo, hi = (b, a) if reverse else (a, b)
    assert s.min(a, b) is lo and s.max(a, b) is hi


def test_nan_and_blocks():
    n = math.nan
    for fn in (s.min, s.max):
        assert fn(n, 1.) == 1.
        assert math.isnan(fn(1., n))
        assert fn((n, 1), (1., 2)) == (1., 2)
        assert math.isnan(fn((1., 2), (n, 1))[0])
        assert fn(node(1), node(2))['hd'] == (1 if fn is s.min else 2)
    a = Block({'z': 1, 'a': 9}, tag=0, fields=('z', 'a'))
    b = Block({'z': 2, 'a': 0}, tag=0, fields=('z', 'a'))
    assert s.min(a, b) is a
    assert s.max((1, 2), (1, 3)) == (1, 3)


def test_prints(capfdbinary):
    s.print_string('a'); s.print_int(-42); s.print_float(1.)
    s.print_char(255); s.print_newline(None); s.print_endline('done')
    assert capfdbinary.readouterr().out == b'a-421.\xff\ndone\n'


def test_flush(monkeypatch):
    import io
    class Output(io.StringIO):
        flushed = False
        def flush(self):
            self.flushed = True
    stream = Output()
    monkeypatch.setattr('sys.stdout', stream)
    s.print_newline(None)
    assert stream.flushed and stream.getvalue() == '\n'


@pytest.mark.parametrize('payload', [None, 1])
def test_option_presence(payload):
    from melange_runtime.caml_option import NONE, SomeBox, some
    values = [NONE, SomeBox(0), SomeBox(1), some(payload)]
    for i, a in enumerate(values):
        for j, b in enumerate(values):
            assert s.min(a, b) is (a if i <= j else b)
            assert s.max(a, b) is (a if i >= j else b)
    assert s.min(some(some(1)), NONE) == NONE
    assert s.max(NONE, some(some(1))) == 1


def test_polyvariant_hash_order():
    from melange_runtime.caml_polyvar import poly_tag, poly_block
    for low, high in [(poly_tag('Z'), poly_tag('AA')),
                      (poly_tag('AA'), poly_block('Z', 0)),
                      (poly_block('Z', 9), poly_block('AA', 0)),
                      (poly_block('Z', 1), poly_block('Z', 2)),
                      (poly_tag('Long_constructor'), poly_tag('AA'))]:
        for a, b in [(low, high), (high, low)]:
            assert s.min(a, b) is low
            assert s.max(a, b) is high


def test_inlined_print_endline_uses_byte_writer(capfdbinary):
    from melange_runtime.stdio import print_endline
    print_endline('\udcff')
    assert capfdbinary.readouterr().out == b'\xff\n'


@pytest.mark.parametrize('depth', [0, 1, 2])
def test_option_before_function(depth):
    from melange_runtime.caml_option import NONE, SomeBox, some
    f = lambda x: x + 1
    absent = NONE if depth == 0 else SomeBox(depth - 1)
    present = some(f)
    for _ in range(depth):
        present = some(present)
    for a, b in [(absent, present), (present, absent)]:
        assert s.min(a, b) is absent
        assert s.max(a, b) is present


@pytest.mark.parametrize('operation', [s.min, s.max])
def test_reached_function_comparison(operation):
    f = lambda x: x + 1
    g = lambda x: x + 2
    # Unlike total compare, native min/max reject even the same closure.
    for a, b in [(f, g), (g, f), (f, f)]:
        with pytest.raises(caml_exceptions.CamlError) as error:
            operation(a, b)
        assert error.value.value == {
            'MEL_EXN_ID': 'Invalid_argument', '_1': 'compare: functional value'}
