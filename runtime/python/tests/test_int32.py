# SPDX-License-Identifier: MIT

import pytest

from melange_runtime import caml_int32 as i32


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, 0), (1, 1), (-1, -1), (0x7FFFFFFF, 2147483647),
        (0x80000000, -2147483648), (-2147483648, -2147483648),
        (-2147483649, 2147483647), (0xFFFFFFFF, -1), (1 << 32, 0),
        (-(1 << 32), 0), ((1 << 4096) + 123, 123),
        (-(1 << 4096) - 123, -123),
    ],
)
def test_to_int32(value, expected):
    assert i32.to_int32(value) == expected


def test_constants():
    assert i32.MIN_INT == -2147483648
    assert i32.MAX_INT == 2147483647


@pytest.mark.parametrize(
    "op, operands, expected",
    [
        (i32.add, (2147483647, 1), -2147483648),
        (i32.add, (-2147483648, -2147483648), 0),
        (i32.add, ((1 << 4096) + 7, -2), 5),
        (i32.sub, (-2147483648, 1), 2147483647),
        (i32.sub, (0, -2147483648), -2147483648),
        (i32.neg, (-2147483648,), -2147483648),
        (i32.neg, (2147483647,), -2147483647),
        (i32.mul, (0x10000, 0x10000), 0),
        (i32.mul, (65535, 65535), -131071),
        (i32.mul, (-2147483648, -1), -2147483648),
        (i32.mul, (2147483647, 2147483647), 1),
        (i32.mul, (-7, 3), -21),
        (i32.land, (-1, 0x80000000), -2147483648),
        (i32.land, (0xAAAAAAAA, 0x55555555), 0),
        (i32.lor, (0xAAAAAAAA, 0x55555555), -1),
        (i32.lor, (0, 0x80000000), -2147483648),
        (i32.lxor, (0xAAAAAAAA, 0x55555555), -1),
        (i32.lxor, (-1, -1), 0),
        (i32.lnot, (0,), -1), (i32.lnot, (-1,), 0),
        (i32.lnot, (-2147483648,), 2147483647),
    ],
)
def test_arithmetic_and_bitwise(op, operands, expected):
    assert op(*operands) == expected


@pytest.mark.parametrize(
    "a, b, quotient, remainder",
    [
        (-7, 2, -3, -1), (7, -2, -3, 1), (-7, -2, 3, -1),
        (7, 2, 3, 1), (-2147483648, -1, -2147483648, 0),
        (-2147483648, 1, -2147483648, 0),
        (2147483647, 3, 715827882, 1),
        (-2147483648, 3, -715827882, -2),
        (1, -2147483648, 0, 1), (-1, 2, 0, -1), (0, -2, 0, 0),
        ((1 << 4096) - 7, (1 << 4096) + 2, -3, -1),
        (7, 0xFFFFFFFF, -7, 0),
    ],
)
def test_division_and_remainder(a, b, quotient, remainder):
    assert i32.div(a, b) == quotient
    assert i32.mod_(a, b) == remainder
    assert i32.to_int32(quotient * i32.to_int32(b) + remainder) == i32.to_int32(a)


@pytest.mark.parametrize("op", [i32.div, i32.mod_])
@pytest.mark.parametrize("divisor", [0, 1 << 32, -(1 << 4096)])
def test_division_by_zero(op, divisor):
    with pytest.raises(i32.CamlDivisionByZero):
        op(7, divisor)
    assert issubclass(i32.CamlDivisionByZero, ZeroDivisionError)


@pytest.mark.parametrize(
    "op, a, n, expected",
    [
        (i32.lsr, -1, 1, 2147483647), (i32.lsr, -1, 0, -1),
        (i32.asr, -1, 1, -1), (i32.lsl, 1, 31, -2147483648),
        (i32.lsl, 1, 32, 1), (i32.lsl, 1, 33, 2),
        (i32.lsl, 1, -1, -2147483648), (i32.lsl, 1, -32, 1),
        (i32.lsl, -1, 1, -2), (i32.lsl, -2147483648, 1, 0),
        (i32.lsr, -1, -1, 1), (i32.lsr, -1, 32, -1),
        (i32.lsr, -2147483648, 31, 1), (i32.lsr, -1, 33, 2147483647),
        (i32.asr, -2147483648, -1, -1), (i32.asr, -1, 32, -1),
        (i32.asr, 0xFFFFFFFF, 0, -1),
        (i32.asr, 2147483647, 1, 1073741823),
        (i32.lsl, (1 << 4096) + 1, (1 << 4096) + 1, 2),
    ],
)
def test_shifts(op, a, n, expected):
    assert op(a, n) == expected


def test_aliases():
    assert i32.imul is i32.mul
    assert i32.mod is i32.mod_
    assert i32.band is i32.logand is i32.land
    assert i32.bor is i32.logor is i32.lor
    assert i32.bxor is i32.logxor is i32.lxor
    assert i32.bnot is i32.lognot is i32.lnot


@pytest.mark.parametrize("a,b", [(-7, 2), (7, -2), (-7, -2), (-2147483648, -1)])
def test_unchecked_nonzero_matches_checked(a, b):
    assert i32.div_unchecked(a, b) == i32.div(a, b)
    assert i32.mod_unchecked(a, b) == i32.mod_(a, b)


@pytest.mark.parametrize("b", [0, 1 << 32])
def test_unchecked_zero_matches_javascript(b):
    import math

    assert type(i32.div_unchecked(1, b)) is int
    assert i32.div_unchecked(1, b) == 0
    assert math.isnan(i32.mod_unchecked(1, b))


@pytest.mark.parametrize("x,expected", [
    (float('nan'), 0), (float('inf'), 0), (-float('inf'), 0),
    (3.9, 3), (-3.9, -3), (4294967297.9, 1), (-0.0, 0),
])
def test_float_to_int32(x, expected):
    assert type(i32.to_int32(x)) is int
    assert i32.to_int32(x) == expected


def test_nan_composes_with_integer_operations():
    import math

    nan = i32.mod_unchecked(1, 0)
    assert math.isnan(nan)
    assert i32.lor(nan, 1) == i32.lor(1, nan) == 1
    assert i32.land(nan, 1) == 0
    assert i32.lxor(nan, 1) == 1
    assert i32.lnot(nan) == -1
    assert i32.lsl(nan, 1) == i32.lsr(nan, 1) == i32.asr(nan, 1) == 0
    assert i32.lsl(1, nan) == i32.lsr(1, nan) == i32.asr(1, nan) == 1
    assert i32.add(nan, 1) == i32.sub(nan, 1) == i32.mul(nan, 1) == i32.neg(nan) == 0
    assert i32.div_unchecked(nan, 2) == i32.div_unchecked(1, nan) == 0
    assert math.isnan(i32.mod_unchecked(nan, 2))
    assert math.isnan(i32.mod_unchecked(1, nan))
