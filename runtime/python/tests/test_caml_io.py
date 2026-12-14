from melange_runtime.caml_io import flush, print_endline, print_string


def test_print_endline(capsys):
    print_endline("hello")
    out, err = capsys.readouterr()
    assert out == "hello\n"
    assert err == ""


def test_print_string_and_flush(capsys):
    print_string("hello")
    flush()
    out, err = capsys.readouterr()
    assert out == "hello"
    assert err == ""


# SPDX-License-Identifier: MIT
import os
from pathlib import Path
import subprocess
import sys

import pytest
from melange_runtime import caml_io as io, caml_sys as system
from melange_runtime.caml_exceptions import CamlError


def raises_ocaml(name, fn, *args):
    with pytest.raises(CamlError) as caught:
        fn(*args)
    assert caught.value.value["MEL_EXN_ID"] == name


def test_file_roundtrip(tmp_path):
    path = tmp_path / "bytes"
    out = io.caml_ml_open_descriptor_out(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600))
    raw = b"A\xc3\xa9\xff\x00"
    text = raw.decode("utf-8", "surrogateescape")
    io.caml_ml_output(out, text, 1, 3)
    io.caml_ml_output_bytes(out, bytearray(raw), 0, len(raw))
    io.caml_ml_output_char(out, 255)
    io.caml_ml_output_int(out, -2147483647)
    io.caml_ml_flush(out)
    assert path.read_bytes() == raw[1:4] + raw + b"\xff\x80\x00\x00\x01"
    assert io.caml_ml_pos_out(out) == 13
    assert io.caml_ml_channel_size_64(out) == 13
    assert io.caml_ml_pos_out_64(out) == 13
    io.caml_ml_seek_out_64(out, 0)
    io.caml_ml_output_char(out, 33)
    io.caml_ml_seek_out(out, 13)
    io.caml_ml_set_channel_name(out, "named")
    io.caml_ml_set_binary_mode(out, True)
    channels = io.caml_ml_out_channels_list()
    assert channels["hd"] is out
    io.caml_ml_close_channel(out)
    assert out.closed
    io.caml_ml_flush(out)
    raises_ocaml("Sys_error", io.caml_ml_output_char, out, 65)
    io.caml_ml_close_channel(out)

    inp = io.caml_ml_open_descriptor_in(os.open(path, os.O_RDONLY))
    assert io.caml_ml_channel_size(inp) == 13
    assert io.caml_ml_input_char(inp) == 33
    data = bytearray(8)
    assert io.caml_ml_input(inp, data, 0, 8) == 8
    assert data == (raw[2:4] + raw + b"\xff")
    assert io.caml_ml_input_int(inp) == -2147483647
    assert io.caml_ml_pos_in_64(inp) == 13
    raises_ocaml("End_of_file", io.caml_ml_input_char, inp)
    raises_ocaml("End_of_file", io.caml_ml_input_int, inp)
    assert io.caml_ml_input(inp, data, 0, 8) == 0
    io.caml_ml_seek_in_64(inp, 0)
    assert io.caml_ml_pos_in(inp) == 0
    io.caml_ml_seek_in(inp, 12)
    raises_ocaml("End_of_file", io.caml_ml_input_int, inp)
    io.caml_ml_close_channel(inp)
    raises_ocaml("Sys_error", io.caml_ml_input_char, inp)


@pytest.mark.parametrize("offset,length", [(-1, 1), (0, -1), (2, 2), (4, 0)])
def test_bounds(tmp_path, offset, length):
    path = tmp_path / "file"
    path.write_bytes(b"abc")
    inp = io.caml_ml_open_descriptor_in(os.open(path, os.O_RDONLY))
    out = io.caml_ml_open_descriptor_out(os.open(path, os.O_WRONLY))
    try:
        raises_ocaml("Invalid_argument", io.caml_ml_input, inp, bytearray(3), offset, length)
        raises_ocaml("Invalid_argument", io.caml_ml_output, out, "abc", offset, length)
        raises_ocaml("Invalid_argument", io.caml_ml_output_bytes, out, bytearray(3), offset, length)
    finally:
        io.caml_ml_close_channel(inp)
        io.caml_ml_close_channel(out)


def test_scan_line(tmp_path):
    path = tmp_path / "lines"
    path.write_bytes(b"ab\n" + b"x" * io.BUFFER_SIZE + b"tail")
    ch = io.caml_ml_open_descriptor_in(os.open(path, os.O_RDONLY))
    try:
        assert io.caml_ml_input_scan_line(ch) == 3
        assert io.caml_ml_input_scan_line(ch) == 3
        assert io.caml_ml_pos_in(ch) == 0
        assert bytes(io.caml_ml_input_char(ch) for _ in range(3)) == b"ab\n"
        # The retained remainder of the first refill is reported negatively.
        n = io.caml_ml_input_scan_line(ch)
        assert n == -io.BUFFER_SIZE
        buf = bytearray(-n)
        assert io.caml_ml_input(ch, buf, 0, -n) == -n
        assert buf == b"x" * io.BUFFER_SIZE
        assert io.caml_ml_input_scan_line(ch) == -4
        assert io.caml_ml_input_char(ch) == ord("t")
        assert io.caml_ml_input_scan_line(ch) == -3
        io.caml_ml_seek_in(ch, path.stat().st_size)
        assert io.caml_ml_input_scan_line(ch) == 0
    finally:
        io.caml_ml_close_channel(ch)


def run_python(source, *args, merged=False):
    env = dict(os.environ, PYTHONPATH=str(Path(io.__file__).resolve().parents[1]))
    return subprocess.run([sys.executable, "-c", source, *map(str, args)], env=env,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT if merged else subprocess.PIPE)


@pytest.mark.parametrize("explicit_exit", [False, True])
def test_exit_flush(tmp_path, explicit_exit):
    path = tmp_path / "exit"
    result = run_python("""
import sys
from melange_runtime import caml_io as io, caml_sys as s
ch = io.caml_ml_open_descriptor_out(s.caml_sys_open(sys.argv[1],
    {"hd": 1, "tl": {"hd": 3, "tl": {"hd": 4, "tl": 0}}}, 384))
io.caml_ml_output(ch, "buffered", 0, 8)
""" + ("s.caml_sys_exit(7)" if explicit_exit else ""), path)
    assert result.returncode == (7 if explicit_exit else 0)
    assert result.stderr == b""
    assert path.read_bytes() == b"buffered"


def test_standard_descriptors_and_order():
    result = run_python("""
from melange_runtime import caml_io as io
a = io.caml_ml_open_descriptor_out(1)
b = io.caml_ml_open_descriptor_out(2)
for ch, text in [(a, "a"), (b, "b"), (a, "c"), (b, "d")]:
    io.caml_ml_output(ch, text, 0, 1)
    io.caml_ml_flush(ch)
io.caml_print_endline("é")
io.caml_prerr_endline("\\udcff")
""", merged=True)
    assert result.returncode == 0
    assert result.stdout == b"abcd\xc3\xa9\n\xff\n"


def test_standard_input():
    result = subprocess.run([sys.executable, "-c", """
from melange_runtime import caml_io as io
ch = io.caml_ml_open_descriptor_in(0)
assert io.caml_ml_input_char(ch) == 255
"""], input=b"\xff", capture_output=True,
        env=dict(os.environ, PYTHONPATH=str(Path(io.__file__).resolve().parents[1])))
    assert result.returncode == 0, result.stderr


def test_marshal_rejected():
    raises_ocaml("Invalid_argument", io.caml_input_value, None)
    raises_ocaml("Invalid_argument", io.caml_output_value, None, None, 0)


def test_invalid_descriptor():
    raises_ocaml("Sys_error", io.caml_ml_open_descriptor_in, -1)
    raises_ocaml("Sys_error", io.caml_ml_open_descriptor_out, -1)


def test_pipe_input_returns_available_bytes():
    env = dict(os.environ, PYTHONPATH=str(Path(io.__file__).resolve().parents[1]))
    result = subprocess.run([sys.executable, "-c", """
import os
from melange_runtime import caml_io as io
reader, writer = os.pipe()
os.write(writer, b"abc")
ch = io.caml_ml_open_descriptor_in(reader)
buf = bytearray(10)
assert io.caml_ml_input(ch, buf, 0, 10) == 3
assert buf[:3] == b"abc"
os.close(writer)
io.caml_ml_close_channel(ch)
"""], env=env, capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("operation", ["input", "char", "int", "scan"])
def test_nonblocking_fifo(tmp_path, operation):
    path = tmp_path / "fifo"
    os.mkfifo(path)
    flags = {"hd": 0, "tl": {"hd": 8, "tl": 0}}
    ch = io.caml_ml_open_descriptor_in(system.caml_sys_open(str(path), flags, 0))
    writer = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
    fn, args = {
        "input": (io.caml_ml_input, (ch, bytearray(4), 0, 4)),
        "char": (io.caml_ml_input_char, (ch,)),
        "int": (io.caml_ml_input_int, (ch,)),
        "scan": (io.caml_ml_input_scan_line, (ch,)),
    }[operation]
    try:
        raises_ocaml("Sys_blocked_io", fn, *args)
        if operation == "scan":
            os.write(writer, b"ab")
            raises_ocaml("Sys_blocked_io", fn, *args)
            assert ch.pending == b"ab"
            os.write(writer, b"\n")
            assert io.caml_ml_input_scan_line(ch) == 3
            assert bytes(io.caml_ml_input_char(ch) for _ in range(3)) == b"ab\n"
        os.close(writer)
        writer = None
        if operation in ("char", "int"):
            raises_ocaml("End_of_file", fn, *args)
        else:
            assert fn(*args) == 0
    finally:
        if writer is not None:
            os.close(writer)
        io.caml_ml_close_channel(ch)


def test_text_only_stdin(monkeypatch):
    import io as host_io
    monkeypatch.setattr(sys, "stdin", host_io.StringIO("éZ"))
    ch = io.caml_ml_open_descriptor_in(0)
    data = bytearray(1)
    assert io.caml_ml_input(ch, data, 0, 1) == 1
    assert data == b"\xc3"
    assert io.caml_ml_input(ch, data, 0, 1) == 1
    assert data == b"\xa9"
    assert io.caml_ml_input_char(ch) == ord("Z")
    raises_ocaml("End_of_file", io.caml_ml_input_char, ch)

    monkeypatch.setattr(sys, "stdin", host_io.StringIO("éZ"))
    ch = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_input_char(ch) == 0xc3
    assert io.caml_ml_input_char(ch) == 0xa9
    assert io.caml_ml_input_scan_line(ch) == -1
    assert io.caml_ml_input_char(ch) == ord("Z")
    assert io.caml_ml_input_scan_line(ch) == 0


def test_large_positions(tmp_path):
    path = tmp_path / "sparse"
    ch = io.caml_ml_open_descriptor_out(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    try:
        io.caml_ml_seek_out_64(ch, 2**31 - 1)
        assert io.caml_ml_pos_out(ch) == 2**31 - 1
        io.caml_ml_output_char(ch, 0)
        assert io.caml_ml_pos_out_64(ch) == 2**31
        raises_ocaml("Sys_error", io.caml_ml_pos_out, ch)
        assert io.caml_ml_channel_size_64(ch) == 2**31
        raises_ocaml("Sys_error", io.caml_ml_channel_size, ch)
        io.caml_ml_output_char(ch, 0)
        assert io.caml_ml_pos_out_64(ch) == 2**31 + 1
    finally:
        io.caml_ml_close_channel(ch)
    io.caml_ml_flush(ch)
    io.caml_ml_close_channel(ch)

    ch = io.caml_ml_open_descriptor_in(os.open(path, os.O_RDONLY))
    try:
        assert io.caml_ml_channel_size_64(ch) == 2**31 + 1
        raises_ocaml("Sys_error", io.caml_ml_channel_size, ch)
        io.caml_ml_seek_in_64(ch, 2**31 - 1)
        assert io.caml_ml_pos_in(ch) == 2**31 - 1
        assert io.caml_ml_input_char(ch) == 0
        assert io.caml_ml_pos_in_64(ch) == 2**31
        raises_ocaml("Sys_error", io.caml_ml_pos_in, ch)
    finally:
        io.caml_ml_close_channel(ch)


def test_read_blocked_error():
    import errno
    import io as host_io
    # Exercise the exception path independently of BufferedReader's None path.
    class Blocked(host_io.BytesIO):
        def read1(self, length):
            raise BlockingIOError(errno.EAGAIN, "would block")
    ch = io.Channel(Blocked())
    raises_ocaml("Sys_blocked_io", io.caml_ml_input_char, ch)
    raises_ocaml("Sys_blocked_io", io.caml_ml_input_scan_line, ch)



def test_buffered_stdin_without_descriptor(monkeypatch):
    import io as host_io
    stdin = host_io.TextIOWrapper(host_io.BufferedReader(host_io.BytesIO(b"A")))
    monkeypatch.setattr(sys, "stdin", stdin)
    ch = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_input_char(ch) == 65
    raises_ocaml("End_of_file", io.caml_ml_input_char, ch)
    io.caml_ml_seek_in(ch, 0)
    assert io.caml_ml_channel_size(ch) == 1
    assert io.caml_ml_input_scan_line(ch) == -1
    assert io.caml_ml_pos_in(ch) == 0
    assert io.caml_ml_input_char(ch) == 65


def test_text_stdin_byte_seek_replay(monkeypatch):
    import io as host_io
    monkeypatch.setattr(sys, "stdin", host_io.StringIO("éZ"))
    ch = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_input_char(ch) == 195
    saved = io.caml_ml_pos_in(ch)
    assert saved == 1
    assert io.caml_ml_input_char(ch) == 169
    io.caml_ml_seek_in(ch, saved)
    assert io.caml_ml_input_char(ch) == 169
    assert io.caml_ml_input_char(ch) == 90


def test_text_stdin_emoji_byte_positions(monkeypatch):
    import io as host_io
    monkeypatch.setattr(sys, "stdin", host_io.StringIO("😀Z"))
    ch = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_channel_size(ch) == 5
    assert io.caml_ml_input_char(ch) == 0xf0
    assert io.caml_ml_pos_in(ch) == io.caml_ml_pos_in_64(ch) == 1
    assert io.caml_ml_channel_size_64(ch) == 5
    assert bytes(io.caml_ml_input_char(ch) for _ in range(3)) == b"\x9f\x98\x80"
    assert io.caml_ml_pos_in(ch) == io.caml_ml_pos_in_64(ch) == 4
    io.caml_ml_seek_in_64(ch, 2)
    assert io.caml_ml_input_char(ch) == 0x98
    assert io.caml_ml_input_scan_line(ch) == -2
    assert io.caml_ml_pos_in(ch) == 3
    assert io.caml_ml_channel_size(ch) == 5
    assert io.caml_ml_pos_in(ch) == 3
    assert bytes(io.caml_ml_input_char(ch) for _ in range(2)) == b"\x80Z"
    assert io.caml_ml_pos_in_64(ch) == 5


def test_text_stdin_initial_cursor(monkeypatch):
    import io as host_io
    stdin = host_io.StringIO("é😀Z")
    stdin.seek(1)
    monkeypatch.setattr(sys, "stdin", stdin)
    ch = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_pos_in(ch) == 2
    assert io.caml_ml_input_char(ch) == 0xf0
    assert io.caml_ml_pos_in(ch) == 3
    assert io.caml_ml_channel_size(ch) == 7
    io.caml_ml_seek_in(ch, 1)
    assert io.caml_ml_input_char(ch) == 0xa9



def test_seekable_text_wrapper_byte_view():
    import io as host_io
    text = host_io.TextIOWrapper(host_io.BytesIO("é😀Z".encode()), encoding="utf-8")
    assert text.read(1) == "é"
    ch = io.Channel(text)
    assert io.caml_ml_pos_in(ch) == 2
    assert io.caml_ml_channel_size(ch) == 7
    assert io.caml_ml_input_char(ch) == 0xf0
    io.caml_ml_seek_in(ch, 3)
    assert io.caml_ml_input_char(ch) == 0x9f
    io.caml_ml_close_channel(ch)
    raises_ocaml("Sys_error", io.caml_ml_input_char, ch)


def test_nonseekable_text_byte_position():
    import io as host_io
    class TextPipe(host_io.StringIO):
        def seekable(self):
            return False

        def tell(self):
            raise host_io.UnsupportedOperation("tell")

        def seek(self, *args):
            raise host_io.UnsupportedOperation("seek")

    ch = io.Channel(TextPipe("😀Z"))
    assert io.caml_ml_input_char(ch) == 0xf0
    assert io.caml_ml_pos_in(ch) == 1
    assert io.caml_ml_input_scan_line(ch) == -4
    assert io.caml_ml_pos_in(ch) == 1
    assert bytes(io.caml_ml_input_char(ch) for _ in range(4)) == b"\x9f\x98\x80Z"
    assert io.caml_ml_pos_in_64(ch) == 5
    raises_ocaml("Sys_error", io.caml_ml_seek_in, ch, 0)
    raises_ocaml("Sys_error", io.caml_ml_channel_size, ch)



@pytest.mark.parametrize("reader", ["host", "channel"])
def test_text_stdin_shared_backing_cursor(monkeypatch, reader):
    import io as host_io
    monkeypatch.setattr(sys, "stdin", host_io.StringIO("AB"))
    first = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_input_char(first) == 65
    if reader == "host":
        assert sys.stdin.read(1) == "B"
        assert io.caml_ml_pos_in(first) == 2
        raises_ocaml("End_of_file", io.caml_ml_input_char, first)
    else:
        second = io.caml_ml_open_descriptor_in(0)
        assert io.caml_ml_input_char(second) == 66
        assert io.caml_ml_pos_in(first) == 2


def test_text_stdin_shared_utf8_cursor(monkeypatch):
    import io as host_io
    monkeypatch.setattr(sys, "stdin", host_io.StringIO("éZ"))
    first = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_input_char(first) == 195
    second = io.caml_ml_open_descriptor_in(0)
    assert io.caml_ml_input_char(second) == 169
    io.caml_ml_seek_in(second, 1)
    assert io.caml_ml_input_char(first) == 169
    assert sys.stdin.read(1) == "Z"
    assert io.caml_ml_pos_in(first) == 3


def test_text_stdout_byte_positions(monkeypatch):
    import io as host_io
    monkeypatch.setattr(sys, "stdout", host_io.StringIO())
    ch = io.caml_ml_open_descriptor_out(1)
    try:
        io.caml_ml_output(ch, "é", 0, 2)
        assert sys.stdout.getvalue() == "é"
        assert io.caml_ml_channel_size(ch) == 2
        assert io.caml_ml_channel_size_64(ch) == 2
        assert io.caml_ml_pos_out(ch) == 2
        assert io.caml_ml_pos_out_64(ch) == 2
        # Host writes and a second channel share the same byte coordinate.
        sys.stdout.write("😀")
        assert io.caml_ml_pos_out(ch) == 6
        second = io.caml_ml_open_descriptor_out(1)
        try:
            io.caml_ml_seek_out_64(second, 1)
            io.caml_ml_output_char(ch, ord("!"))
            assert sys.stdout.getvalue().encode("utf-8", "surrogateescape") == b"\xc3!" + "😀".encode()
            assert io.caml_ml_pos_out_64(second) == 2
            assert io.caml_ml_channel_size(ch) == 6
        finally:
            io.caml_ml_close_channel(second)
    finally:
        io.caml_ml_close_channel(ch)
