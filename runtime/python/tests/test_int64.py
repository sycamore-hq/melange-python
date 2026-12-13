# SPDX-License-Identifier: MIT
import math
import random
import struct
import pytest
from melange_runtime import caml_int64 as i, caml_int32 as j
from melange_runtime.caml_exceptions import CamlError


def signed(n, width=64):
    n %= 2 ** width
    return n - 2 ** width if n >= 2 ** (width - 1) else n


rng = random.Random(808)
VALUES = [i.MIN_INT, i.MAX_INT, -1, 0, 1, -7, 3] + [
    rng.randrange(-(1 << 63), 1 << 63) for _ in range(25)]


@pytest.mark.parametrize("a", VALUES)
@pytest.mark.parametrize("b", [i.MIN_INT, i.MAX_INT, -3, -1, 0, 1, 3])
def test_arithmetic(a, b):
    assert i.add(a, b) == signed(a + b)
    assert i.sub(a, b) == signed(a - b)
    assert i.mul(a, b) == signed(a * b)
    assert i.neg(a) == signed(-a)
    assert i.bit_and(a, b) == signed(a & b)
    assert i.bit_or(a, b) == signed(a | b)
    assert i.bit_xor(a, b) == signed(a ^ b)
    assert i.compare(a, b) == (a > b) - (a < b)
    if b:
        q = abs(a) // abs(b)
        q *= -1 if (a < 0) != (b < 0) else 1
        assert i.div(a, b) == signed(q)
        assert i.mod(a, b) == a - q * b
    else:
        for fn in (i.div, i.mod):
            with pytest.raises(CamlError) as exc:
                fn(a, b)
            assert exc.value.value["MEL_EXN_ID"] == "Division_by_zero"


@pytest.mark.parametrize("a", VALUES)
@pytest.mark.parametrize("n", [-65, -1, 0, 1, 31, 32, 63, 64, 65, 128])
def test_shifts(a, n):
    assert i.lsl(a, n) == signed(a << (n % 64))
    assert i.asr(a, n) == a >> (n % 64)
    assert i.lsr(a, n) == signed((a % (1 << 64)) >> (n % 64))


@pytest.mark.parametrize("a", VALUES)
def test_conversions(a):
    for fn in (i.to_int, i.to_int32, i.to_nativeint):
        assert fn(a) == signed(a, 32)
    for fn in (i.of_int, i.of_int32, i.of_nativeint):
        assert fn(signed(a, 32)) == signed(a, 32)
    assert i.to_string(a) == str(a)
    assert i.format("%d", a) == str(a)
    assert i.format("%x", a) == format(a % (1 << 64), "x")
    assert i.bswap(i.bswap(a)) == a
    assert i.to_float(a) == float(a)
    assert j.bswap(j.bswap(signed(a, 32))) == signed(a, 32)
    assert j.compare(signed(a, 32), 0) == (signed(a, 32) > 0) - (signed(a, 32) < 0)


@pytest.mark.parametrize("x", [0., -0., 1., -1., 1.5, -1.5, math.inf, -math.inf, math.nan, 1e300])
def test_floats(x):
    bits = struct.pack("<d", x)
    assert struct.pack("<d", i.float_of_bits(i.bits_of_float(x))) == bits
    if math.isfinite(x) and -(1 << 63) <= x < 1 << 63:
        assert i.of_float(x) == int(x)
    else:
        assert i.of_float(x) == i.MIN_INT
    if math.isfinite(x) and abs(x) < 1e30:
        assert j.float_of_bits(j.bits_of_float(x)) == x
        assert j.of_float(x) == signed(int(x), 32)
        assert j.to_float(int(x)) == float(int(x))


@pytest.mark.parametrize("fmt,expected", [("%u", "18446744073709551615"),
    ("%#x", "0xffffffffffffffff"), ("%020d", "-0000000000000000001"),
    ("%+5d", "   -1"), ("%.3d", "-001")])
def test_format(fmt, expected):
    assert i.format(fmt, -1) == expected


def test_float32_overflow_and_specials():
    assert j.bits_of_float(1e300) == 0x7f800000
    assert j.bits_of_float(-1e300) == -0x800000
    assert math.isnan(j.float_of_bits(0x7fc00000))
    assert j.of_float(math.inf) == 0
    assert j.of_float(math.nan) == 0
    assert j.bits_of_float(-0.) == -(1 << 31)
    assert i.of_float(float(-(1 << 63))) == -(1 << 63)
    assert i.of_float(math.nextafter(float(1 << 63), 0.)) == (1 << 63) - 1024


@pytest.mark.parametrize("fmt,value,expected", [
    ("%Ld", -(1 << 63), "-9223372036854775808"),
    ("%Li", -42, "-42"), ("%Lu", -1, "18446744073709551615"),
    ("%Lx", -1, "ffffffffffffffff"), ("%016LX", 42, "000000000000002A"),
    ("%Lo", -1, "1777777777777777777777"),
    ("%ld", -(1 << 63), "-9223372036854775808"),
    ("%nd", -(1 << 63), "-9223372036854775808"),
    ("%+#025.20Ld", -42, "    -00000000000000000042"),
])
def test_length_modified_format(fmt, value, expected):
    assert i.format(fmt, value) == expected


@pytest.mark.parametrize("fmt", ["%LLd", "%lLd", "%Ln", "%L", "Ld"])
def test_invalid_length_modified_format(fmt):
    with pytest.raises(CamlError):
        i.format(fmt, 42)


def test_native_format_length_limit():
    assert i.format("%" + "0" * 27 + "d", 42) == "42"
    for fmt in ("%" + "0" * 28 + "d", "%" + "0" * 27 + "Ld"):
        with pytest.raises(CamlError) as exc:
            i.format(fmt, 42)
        assert exc.value.value["_1"] == "format_int: format too long"
