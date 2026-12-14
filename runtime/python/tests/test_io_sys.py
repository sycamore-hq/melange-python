# SPDX-License-Identifier: MIT
"""Regressions for embedded text channel I/O."""

import io
import random
import sys
from contextlib import redirect_stdout

import pytest

from melange_runtime import caml_io as c


def test_crlf_text_output_consecutive_appends(monkeypatch):
    stream = io.StringIO(newline="\r\n")
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        c.caml_ml_output(ch, "A\n", 0, 2)
        assert stream.getvalue() == "A\r\n"
        assert c.caml_ml_pos_out(ch) == 3
        c.caml_ml_output_char(ch, ord("B"))
        assert stream.getvalue() == "A\r\nB"
        assert c.caml_ml_pos_out(ch) == c.caml_ml_pos_out_64(ch) == 4
        assert c.caml_ml_channel_size(ch) == c.caml_ml_channel_size_64(ch) == 4
        c.caml_ml_output(ch, "é\n", 0, 3)
        assert stream.getvalue() == "A\r\nBé\r\n"
        assert c.caml_ml_pos_out_64(ch) == 8
        assert c.caml_ml_channel_size_64(ch) == 8
    finally:
        c.caml_ml_close_channel(ch)


def test_text_output_appends_are_incremental(monkeypatch):
    class CountWrites(io.StringIO):
        def __init__(self):
            super().__init__()
            self.chars_written = 0
            self.chars_read = 0
            self.snapshots = 0

        def write(self, text):
            self.chars_written += len(text)
            return super().write(text)

        def read(self, length=-1):
            text = super().read(length)
            self.chars_read += len(text)
            return text

        def getvalue(self):
            self.snapshots += 1
            return super().getvalue()

    stream = CountWrites()
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        for _ in range(1000):
            c.caml_ml_output_char(ch, ord("A"))
        assert stream.chars_written == 1000
        assert stream.chars_read == 1000
        assert stream.snapshots == 1  # initial empty snapshot only
        assert c.caml_ml_pos_out_64(ch) == 1000
        assert c.caml_ml_channel_size_64(ch) == 1000
        assert stream.snapshots == 1
        assert stream.getvalue() == "A" * 1000
    finally:
        c.caml_ml_close_channel(ch)



@pytest.mark.parametrize("text", ["é", "€", "😀", "Aé€😀Z"])
def test_split_utf8_appends_are_canonical(monkeypatch, text):
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        for byte in text.encode("utf-8"):
            c.caml_ml_output_char(ch, byte)
        assert stream.getvalue() == text
        assert c.caml_ml_pos_out(ch) == len(text.encode())
        assert c.caml_ml_channel_size(ch) == len(text.encode())
    finally:
        c.caml_ml_close_channel(ch)


def test_host_truncation_invalidates_size(monkeypatch):
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        c.caml_ml_output(ch, "ABC", 0, 3)
        stream.truncate(1)
        assert stream.getvalue() == "A"
        assert c.caml_ml_channel_size(ch) == c.caml_ml_channel_size_64(ch) == 1
        assert c.caml_ml_pos_out(ch) == 3  # truncate preserves the host cursor
        c.caml_ml_seek_out(ch, 1)
        c.caml_ml_output_char(ch, ord("B"))
        assert stream.getvalue() == "AB"
        assert c.caml_ml_channel_size(ch) == 2
    finally:
        c.caml_ml_close_channel(ch)


def test_crlf_overwrite_preserves_untouched_tail(monkeypatch):
    stream = io.StringIO(newline="\r\n")
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        c.caml_ml_output(ch, "A\n", 0, 2)
        c.caml_ml_output_char(ch, ord("B"))
        c.caml_ml_seek_out(ch, 0)
        c.caml_ml_output_char(ch, ord("X"))
        assert stream.getvalue() == "X\r\nB"
        assert c.caml_ml_channel_size(ch) == 4
        assert c.caml_ml_pos_out(ch) == 1
    finally:
        c.caml_ml_close_channel(ch)


def test_utf8_overwrite_before_crlf(monkeypatch):
    stream = io.StringIO(newline="\r\n")
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        c.caml_ml_output(ch, "é\nZ", 0, 4)
        c.caml_ml_seek_out(ch, 1)
        c.caml_ml_output_char(ch, ord("!"))
        assert stream.getvalue().encode("utf-8", "surrogateescape") == b"\xc3!\r\nZ"
        assert c.caml_ml_channel_size(ch) == 5
        assert c.caml_ml_pos_out(ch) == 2
    finally:
        c.caml_ml_close_channel(ch)



def test_existing_surrogate_tail_is_preserved_on_ascii_append(monkeypatch):
    stream = io.StringIO()
    stream.write("\udcc3\udca9")
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        c.caml_ml_output_char(ch, ord("X"))
        assert stream.getvalue() == "\udcc3\udca9X"
        assert stream.tell() == 3
        assert c.caml_ml_pos_out(ch) == 3
    finally:
        c.caml_ml_close_channel(ch)



def test_utf8_overwrite_preserves_bare_lf_tail(monkeypatch):
    stream = io.StringIO(newline="\r\n")
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    try:
        c.caml_ml_output(ch, "é\nZ", 0, 4)
        c.caml_ml_seek_out(ch, 2)  # replace CR, leaving the existing LF untouched
        c.caml_ml_output_char(ch, ord("X"))
        assert stream.getvalue() == "éX\nZ"
        c.caml_ml_seek_out(ch, 1)
        c.caml_ml_output_char(ch, ord("!"))
        assert stream.getvalue().encode("utf-8", "surrogateescape") == b"\xc3!X\nZ"
    finally:
        c.caml_ml_close_channel(ch)



def test_truncation_keeps_intra_character_byte_cursor(monkeypatch):
    stream = io.StringIO("éZ")
    monkeypatch.setattr(sys, "stdin", stream)
    ch = c.caml_ml_open_descriptor_in(0)
    try:
        assert c.caml_ml_input_char(ch) == 195
        stream.truncate(1)
        assert c.caml_ml_channel_size(ch) == 2
        assert c.caml_ml_pos_in(ch) == 1
        assert c.caml_ml_input_char(ch) == 169
    finally:
        c.caml_ml_close_channel(ch)



@pytest.mark.parametrize("newline", ["\n", "", None, "\r", "\r\n"])
def test_mixed_text_operations_match_byte_buffer(monkeypatch, newline):
    rng = random.Random(829)
    stream = io.StringIO(newline=newline)
    monkeypatch.setattr(sys, "stdout", stream)
    ch = c.caml_ml_open_descriptor_out(1)
    reference = io.BytesIO()
    chunks = [b"A", b"\n", b"\r", b"XY", b"\xc3", b"\xa9",
              b"\xff", "😀".encode(), b""]
    try:
        for _ in range(1000):
            if rng.randrange(3) == 0:
                position = rng.randrange(len(reference.getvalue()) + 3)
                c.caml_ml_seek_out(ch, position)
                reference.seek(position)
            else:
                raw = rng.choice(chunks)
                # Use the host itself as the newline-translation oracle,
                # then apply the stored bytes to an independent byte buffer.
                translated = io.StringIO(newline=newline)
                translated.write(raw.decode("utf-8", "surrogateescape"))
                if raw:
                    reference.write(translated.getvalue().encode("utf-8", "surrogateescape"))
                c.caml_ml_output_bytes(ch, bytearray(raw), 0, len(raw))
            expected = reference.getvalue()
            assert stream.getvalue() == expected.decode("utf-8", "surrogateescape")
            assert c.caml_ml_pos_out(ch) == reference.tell()
            assert c.caml_ml_channel_size(ch) == len(expected)
    finally:
        c.caml_ml_close_channel(ch)



@pytest.mark.parametrize("query", [
    c.caml_ml_channel_size, c.caml_ml_channel_size_64,
    c.caml_ml_pos_out, c.caml_ml_pos_out_64,
])
def test_host_same_character_count_overwrite_updates_output(query):
    with redirect_stdout(io.StringIO()) as stream:
        ch = c.caml_ml_open_descriptor_out(1)
        try:
            c.caml_ml_output_char(ch, ord("A"))
            stream.seek(0)
            stream.write("é")
            assert stream.getvalue() == "é"
            assert query(ch) == 2
            assert c.caml_ml_channel_size(ch) == 2
            assert c.caml_ml_pos_out(ch) == 2
        finally:
            c.caml_ml_close_channel(ch)


def test_host_same_cursor_overwrite_updates_input():
    stream = io.StringIO("AB")
    ch = c.Channel(stream)
    try:
        assert c.caml_ml_input_char(ch) == 65
        stream.write("X")
        stream.seek(1)
        assert c.caml_ml_input_char(ch) == 88
    finally:
        c.caml_ml_close_channel(ch)


def test_seekable_text_wrapper_detects_same_cursor_overwrite():
    stream = io.TextIOWrapper(io.BytesIO(b"AB"), encoding="utf-8")
    ch = c.Channel(stream)
    try:
        assert c.caml_ml_input_char(ch) == 65
        stream.write("X")
        stream.seek(1)
        assert c.caml_ml_input_char(ch) == 88
    finally:
        c.caml_ml_close_channel(ch)



def test_midstream_write_keeps_hidden_host_prefix_edit():
    stream = io.StringIO("ABC")
    ch = c.Channel(stream, output=True)
    try:
        c.caml_ml_seek_out(ch, 1)
        stream.seek(0)
        stream.write("é")
        c.caml_ml_output(ch, "é", 0, 2)
        assert stream.getvalue() == "éé"
        assert c.caml_ml_pos_out(ch) == c.caml_ml_channel_size(ch) == 4
    finally:
        c.caml_ml_close_channel(ch)


def test_split_utf8_append_keeps_host_replaced_lead_byte():
    stream = io.StringIO()
    ch = c.Channel(stream, output=True)
    try:
        c.caml_ml_output_char(ch, 0xc3)
        stream.seek(0)
        stream.write("A")
        c.caml_ml_output_char(ch, 0xa9)
        assert stream.getvalue().encode("utf-8", "surrogateescape") == bytes.fromhex("41 a9")
        assert c.caml_ml_pos_out(ch) == c.caml_ml_channel_size(ch) == 2
    finally:
        c.caml_ml_close_channel(ch)


def test_split_utf8_append_detects_host_added_lead_byte():
    stream = io.StringIO()
    ch = c.Channel(stream, output=True)
    try:
        c.caml_ml_output_char(ch, ord("A"))
        stream.seek(0)
        stream.write("\udcc3")
        c.caml_ml_output_char(ch, 0xa9)
        assert stream.getvalue() == "é"
        assert c.caml_ml_pos_out(ch) == c.caml_ml_channel_size(ch) == 2
    finally:
        c.caml_ml_close_channel(ch)



@pytest.mark.parametrize("cached", [False, True], ids=["fresh", "cached"])
@pytest.mark.parametrize("prefix,initial,raw,expected,host_cursor", [
    ("\udcc3\udca9", "AB", b"X", "\udcc3\udca9X", 3),
    ("\udcc3", "A", b"\xa9", "é", 1),
    ("A", "\udcc3", b"\xa9", "A\udca9", 2),
    ("\udcc3\udca9", "AB", "é".encode(), "\udcc3\udca9é", 3),
])
def test_continuation_only_repair_matches_fresh_and_cached(
        cached, prefix, initial, raw, expected, host_cursor):
    stream = io.StringIO()
    ch = None
    try:
        if cached:
            ch = c.Channel(stream, output=True)
            encoded = initial.encode("utf-8", "surrogateescape")
            c.caml_ml_output(ch, initial, 0, len(encoded))
        stream.seek(0)
        stream.write(prefix)
        stream.truncate()
        if ch is None:
            ch = c.Channel(stream, output=True)
        c.caml_ml_output_bytes(ch, bytearray(raw), 0, len(raw))
        assert stream.getvalue() == expected
        assert stream.tell() == host_cursor
        byte_length = len(expected.encode("utf-8", "surrogateescape"))
        assert c.caml_ml_pos_out(ch) == c.caml_ml_pos_out_64(ch) == byte_length
        assert c.caml_ml_channel_size(ch) == c.caml_ml_channel_size_64(ch) == byte_length
    finally:
        if ch is not None:
            c.caml_ml_close_channel(ch)
        else:
            stream.close()
