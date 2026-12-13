# SPDX-License-Identifier: MIT
"""Regressions for embedded text channel I/O."""

import io
import sys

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
