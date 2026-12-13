# SPDX-License-Identifier: MIT
import pytest
from melange_runtime import caml_bytes as b, caml_string as s
from melange_runtime.caml_exceptions import CamlError


RAW = [b"", "café 日本語 🦀".encode(), bytes(range(256)), b"\xff\xfe\x80\xc0\xed\xa0\x80"]


def invalid(fn, message="index out of bounds"):
    with pytest.raises(CamlError) as exc:
        fn()
    assert exc.value.value["MEL_EXN_ID"] == "Invalid_argument"
    assert exc.value.value["_1"] == message


@pytest.mark.parametrize("raw", RAW)
def test_bytes_and_text(raw):
    text = s.decode(raw)
    buf = b.of_string(text)
    assert buf == raw and b.to_string(buf) == text
    assert b.length(buf) == s.length(text) == len(raw)
    for i, value in enumerate(raw):
        assert b.get(buf, i) == b.get_unchecked(buf, i) == s.get(text, i) == s.get_unchecked(text, i) == value
    assert b.sub(buf, 0, len(raw)) == buf
    assert b.sub(buf, 0, len(raw)) is not buf
    assert s.sub(text, 0, len(raw)) == text
    for pos in range(len(raw) + 1):
        assert s.encode(s.sub(text, pos, len(raw) - pos)) == raw[pos:]
    for index in (-1, len(raw)):
        invalid(lambda: b.get(buf, index))
        invalid(lambda: b.set(buf, index, 0))
        invalid(lambda: s.get(text, index))
    for pos, size in [(-1, 0), (0, -1), (len(raw) + 1, 0), (len(raw), 1)]:
        invalid(lambda: b.sub(buf, pos, size), "String.sub / Bytes.sub")
        invalid(lambda: s.sub(text, pos, size), "String.sub / Bytes.sub")
        invalid(lambda: b.fill(buf, pos, size, 0), "String.fill / Bytes.fill")
        invalid(lambda: b.blit(buf, pos, buf, 0, size), "Bytes.blit")
        invalid(lambda: b.blit(buf, 0, buf, pos, size), "Bytes.blit")
        invalid(lambda: b.blit_string(text, pos, buf, 0, size), "String.blit / Bytes.blit_string")
        invalid(lambda: b.blit_string(text, 0, buf, pos, size), "String.blit / Bytes.blit_string")


def test_mutation_and_overlap():
    invalid(lambda: b.create(-1), "Bytes.create")
    buf = b.create(6)
    b.fill(buf, 0, 6, 255)
    b.set(buf, 0, 0)
    b.set_unchecked(buf, 1, 128)
    assert buf == b"\x00\x80\xff\xff\xff\xff"
    buf = b.of_string("abcdef")
    b.blit(buf, 0, buf, 1, 5)
    assert buf == b"aabcde"
    b.blit(buf, 1, buf, 0, 5)
    assert buf == b"abcdee"
    b.blit_string("é", 1, buf, 0, 1)
    assert buf[0] == 169
    copy = b.of_string(b.to_string(buf))
    copy[0] = 0
    assert buf[0] == 169
    b.fill(buf, 6, 0, 0)
    b.blit(buf, 6, buf, 6, 0)


@pytest.mark.parametrize("width", [2, 4, 8])
@pytest.mark.parametrize("value", [0, 1, -1, 0x123456789abcdef, -(1 << 63), (1 << 64) - 1])
def test_load_store(width, value):
    bits = width * 8
    buf = bytearray(b"x" * (width + 2))
    store = getattr(b, f"set_{bits}")
    load = getattr(b, f"load_{bits}")
    text_load = getattr(s, f"load_{bits}")
    store(buf, 1, value)
    unsigned = value & ((1 << bits) - 1)
    expected = unsigned - (1 << bits) if width != 2 and unsigned >= 1 << (bits - 1) else unsigned
    assert buf == b"x" + unsigned.to_bytes(width, "little") + b"x"
    assert load(buf, 1) == text_load(b.to_string(buf), 1) == expected
    for index in (-1, 3, 100):
        before = buf[:]
        invalid(lambda: load(buf, index))
        invalid(lambda: text_load(b.to_string(buf), index))
        invalid(lambda: store(buf, index, value))
        assert buf == before
    invalid(lambda: load(bytearray(width - 1), 0))


@pytest.mark.parametrize("raw", RAW[1:])
@pytest.mark.parametrize("width", [2, 4, 8])
def test_raw_loads(raw, width):
    for i in range(len(raw) - width + 1):
        expected = int.from_bytes(raw[i:i + width], "little", signed=width != 2)
        assert getattr(s, f"load_{width * 8}")(s.decode(raw), i) == expected


def test_concat_and_comparison():
    assert s.concat(s.decode(b"\xc3"), s.decode(b"\xa9")) == "é"
    assert s.add(s.decode(b"\xed"), s.decode(b"\xa0\x80")) == s.decode(b"\xed\xa0\x80")
    for module, left, right in [(s, s.decode(b"\xff"), "é"), (b, bytearray(b"\xff"), bytearray("é".encode()))]:
        assert module.compare(left, right) == 1
        assert module.equal(left, left) and not module.notequal(left, left)
        assert not module.equal(left, right) and module.notequal(left, right)
        assert module.greaterthan(left, right) and module.greaterequal(left, right)
        assert module.lessthan(right, left) and module.lessequal(right, left)
    for value in [0, 1, 0x1234, 65535, -1, 0x123456]:
        assert b.bswap16(value) == ((value & 255) << 8) | ((value >> 8) & 255)
