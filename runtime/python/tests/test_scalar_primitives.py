# SPDX-License-Identifier: MIT
import math
import pytest
from melange_runtime import caml_float as f, caml_string as s, caml_bytes as b, caml_format as fmt
from melange_runtime.caml_exceptions import CamlError


@pytest.mark.parametrize('a,divisor,sign', [(1.,0.,1), (1.,-0.,-1), (-1.,-0.,1), (-1.,0.,-1)])
def test_signed_division(a, divisor, sign):
    result = f.div(a, divisor)
    assert math.isinf(result) and math.copysign(1, result) == sign


@pytest.mark.parametrize('a', [0., -0., math.nan])
def test_nan_division(a):
    assert math.isnan(f.div(a, 0.))


def test_float_conversion_and_order():
    assert f.to_int(-3.9) == -3
    assert f.to_int(4294967295.) == -1
    assert f.to_int(math.inf) == f.to_int(math.nan) == 0
    assert f.compare(math.nan, math.nan) == 0
    assert f.compare(math.nan, -math.inf) == -1
    assert f.compare(-math.inf, math.nan) == 1
    assert f.compare(-0., 0.) == 0
    assert math.isnan(f.sqrt(-1.))
    assert math.isnan(f.fmod(1., 0.))
    assert f.power(-0., -3.) == -math.inf
    assert f.power(-2., 1025.) == -math.inf
    assert math.copysign(1, f.ceil(-0.2)) == -1


def test_all_bytes_and_canonical_concat():
    raw = bytes(range(256))
    text = s.decode(raw)
    assert s.encode(text) == raw and s.length(text) == 256
    assert [s.get(text, i) for i in range(256)] == list(range(256))
    assert s.add(s.decode(b'\xc3'), s.decode(b'\xa9')) == 'é'
    assert s.compare(s.decode(b'\x80'), '\u0080') < 0
    assert s.compare('a', 'ab') < 0
    for raw in [b'\xed\xa0\x80', b'\xf4\x90\x80\x80', b'\xc0\x80']:
        assert s.encode(s.decode(raw)) == raw


@pytest.mark.parametrize('index', [-1, 3])
def test_checked_bounds(index):
    for call in [lambda: s.get('abc', index), lambda: b.get(bytearray(b'abc'), index),
                 lambda: b.set(bytearray(b'abc'), index, 0)]:
        with pytest.raises(CamlError) as exc:
            call()
        assert exc.value.value['MEL_EXN_ID'] == 'Invalid_argument'
        assert exc.value.value['_1'] == 'index out of bounds'


def test_copy_fill_and_overlap():
    text = 'é\udcff'
    buf = b.of_string(text)
    b.set(buf, 0, 65)
    assert s.encode(text) == b'\xc3\xa9\xff'
    copy = b.to_string(buf)
    b.fill(buf, 0, 3, 66)
    assert s.encode(copy) == b'A\xa9\xff'
    buf = bytearray(b'abcdef')
    b.blit(buf, 0, buf, 1, 5)
    assert buf == b'aabcde'
    with pytest.raises(CamlError):
        b.blit(buf, 0, buf, 0, 7)
    assert len(buf) == 6


def test_numeric_parsing_and_format():
    assert fmt.int_of_string('0xffffffff') == -1
    assert fmt.int_of_string('-42') == -42
    assert fmt.float_of_string('0x1.8p+2') == 6.
    assert math.copysign(1, fmt.float_of_string('-0.')) == -1
    assert fmt.format_int('%08x', -1) == 'ffffffff'
    assert fmt.format_float('%.12g', -0.) == '-0'
    for text in ['', ' 1', '2147483648', '1z']:
        with pytest.raises(CamlError):
            fmt.int_of_string(text)
