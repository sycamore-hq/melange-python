# SPDX-License-Identifier: MIT
"""OCaml byte channels, including non-consuming line scans and exit flushing."""

import atexit
import bisect
import errno
import functools
import io
import os
import sys
import weakref

from .caml_block import Block
from .caml_exceptions import CamlError, End_of_file, Sys_blocked_io
from .caml_string import encode, decode, invalid

BUFFER_SIZE = 65536
_outputs = []
_text_views = weakref.WeakKeyDictionary()


def sys_error(error):
    raise CamlError(Block({"MEL_EXN_ID": "Sys_error", "_1": str(error)},
                          tag=0, fields=("MEL_EXN_ID", "_1"))) from None


def io_operation(fn):
    @functools.wraps(fn)
    def checked(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except OSError as error:
            if isinstance(error, BlockingIOError) or error.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                raise CamlError(Sys_blocked_io) from None
            sys_error(error)
        except ValueError as error:
            sys_error(error)
    return checked


class Channel:
    def __init__(self, file, output=False):
        self.file = file
        self.output = output
        self.pending = bytearray()
        self.text_input = None
        self.text_bytes_read = 0
        self.text_bytes_written = 0
        self.closed = False
        self.name = ""
        self.binary = True
        if output:
            _outputs.append(self)

    def check(self, output=None):
        if self.closed or self.file.closed:
            sys_error("Bad file descriptor")
        if output is not None and self.output != output:
            sys_error("Bad file descriptor")


@io_operation
def caml_ml_open_descriptor_in(fd):
    return Channel(getattr(sys.stdin, "buffer", sys.stdin) if fd == 0
                   else os.fdopen(fd, "rb"))


@io_operation
def caml_ml_open_descriptor_out(fd):
    stream = {1: sys.stdout, 2: sys.stderr}.get(fd)
    return Channel(getattr(stream, "buffer", stream) if stream is not None
                   else os.fdopen(fd, "wb"), True)


@io_operation
def caml_ml_close_channel(ch):
    if ch.closed:
        return
    try:
        ch.file.close()
    finally:
        ch.closed = True
        ch.pending.clear()
        view = _text_views.pop(ch.file, None) if isinstance(ch.file, io.TextIOBase) else None
        if view is not None:
            view.close()
        elif ch.text_input is not None:
            ch.text_input.close()
        if ch in _outputs:
            _outputs.remove(ch)


@io_operation
def caml_ml_flush(ch):
    if ch.output and (ch.closed or ch.file.closed):
        return
    ch.check(True)
    ch.file.flush()


def flush_all():
    for ch in list(_outputs):
        try:
            caml_ml_flush(ch)
        except CamlError:
            pass  # flush every channel even when another channel has failed


atexit.register(flush_all)


def caml_ml_out_channels_list(_unit=None):
    result = 0
    for ch in _outputs:
        if not ch.closed and not ch.file.closed:
            result = Block({"hd": ch, "tl": result}, tag=0, fields=("hd", "tl"))
    return result


def _range(data, offset, length, name):
    if offset < 0 or length < 0 or offset > len(data) - length:
        invalid(name)


@io_operation
def _write(ch, data):
    ch.check(True)
    # Text-only streams are useful for embedding and pytest's capture streams.
    if isinstance(ch.file, io.TextIOBase):
        if ch.file.seekable() and ch.file.readable():
            _text_view(ch.file).write(data)
        else:
            ch.file.write(decode(data))
            ch.text_bytes_written += len(data)
    else:
        view = memoryview(data)
        while view:
            n = ch.file.write(view)
            if not n:
                sys_error("output: short write")
            view = view[n:]


def caml_ml_output(ch, text, offset, length):
    raw = encode(text)
    _range(raw, offset, length, "output")
    _write(ch, raw[offset:offset + length])


def caml_ml_output_bytes(ch, data, offset, length):
    _range(data, offset, length, "output")
    _write(ch, data[offset:offset + length])


def caml_ml_output_char(ch, char):
    _write(ch, bytes([char & 255]))


def caml_ml_output_int(ch, value):
    _write(ch, (value & 0xffffffff).to_bytes(4, "big"))


def _text_snapshot(file):
    """Return bytes, character-end byte offsets/cookies, and the byte cursor."""
    cookie = file.tell()
    if isinstance(file, io.StringIO):
        text = file.getvalue()
        offsets = [0]
        for char in text:
            offsets.append(offsets[-1] + len(encode(char)))
        position = offsets[min(cookie, len(text))] + max(0, cookie - len(text))
        return encode(text), offsets, list(range(len(text) + 1)), position

    try:
        file.seek(0)
        raw = bytearray()
        offsets, cookies = [0], [file.tell()]
        position = 0 if cookies[0] == cookie else None
        while True:
            char = file.read(1)
            if not char:
                break
            raw.extend(encode(char))
            offsets.append(len(raw))
            cookies.append(file.tell())
            if cookies[-1] == cookie:
                position = len(raw)
        if position is None:
            raise OSError("cannot map text position to byte offset")
        return bytes(raw), offsets, cookies, position
    finally:
        file.seek(cookie)


class _TextView(io.BytesIO):
    """A shared byte cursor synchronized with a seekable backing text stream."""

    def __init__(self, file):
        super().__init__()
        self.source = weakref.ref(file)
        self._load(file)

    def _load(self, file):
        raw, self.offsets, self.cookies, position = _text_snapshot(file)
        super().seek(0)
        super().truncate()
        super().write(raw)
        super().seek(position)
        self.host_cookie = file.tell()
        self.host_end = self.cookies[-1]
        self.text_cache = None

    def _stored_text(self):
        if self.text_cache is None:
            data = super().getbuffer()
            try:
                # Preserve the actual character boundaries, including a host
                # StringIO initially containing noncanonical escaped text.
                self.text_cache = "".join(
                    decode(data[left:right])
                    for left, right in zip(self.offsets, self.offsets[1:]))
            finally:
                data.release()
        return self.text_cache

    def _refresh(self, *, content=True):
        file = self.source()
        cookie = file.tell()
        try:
            file.seek(0, os.SEEK_END)
            end = file.tell()
        finally:
            file.seek(cookie)
        if cookie != self.host_cookie:
            self._load(file)
        elif end != self.host_end:
            # Truncate/extend can leave the host cursor unchanged. Keep the
            # exact byte cursor, including a position inside a UTF-8 character.
            position = super().tell()
            self._load(file)
            super().seek(position)
        elif content:
            if isinstance(file, io.StringIO):
                # Observe built-in storage, rather than a subclass's getvalue
                # presentation hook. Only reads/queries do this; appends retain
                # cursor/end validation and never rescan the existing content.
                changed = io.StringIO.getvalue(file) != self._stored_text()
            else:
                raw, offsets, cookies, _ = _text_snapshot(file)
                changed = (raw != super().getvalue()
                           or offsets != self.offsets or cookies != self.cookies)
            if changed:
                self._load(file)
        return file

    def _sync(self, file):
        position = super().tell()
        # The host cannot represent a cursor inside a character. Keep its
        # cursor after that character while retaining the exact byte cursor
        # here for subsequent reads/seeks, including through another channel.
        index = min(bisect.bisect_left(self.offsets, position), len(self.cookies) - 1)
        cookie = self.cookies[index]
        if isinstance(file, io.StringIO) and position > self.offsets[-1]:
            cookie += position - self.offsets[-1]
        file.seek(cookie)
        self.host_cookie = file.tell()

    def read(self, length=-1):
        file = self._refresh()
        raw = super().read(length)
        self._sync(file)
        return raw

    read1 = read

    def tell(self):
        self._refresh()
        return super().tell()

    def seek(self, position, whence=os.SEEK_SET):
        file = self._refresh()
        result = super().seek(position, whence)
        self._sync(file)
        return result

    def _escape_window(self, index, direction):
        """Find at most three adjacent one-byte surrogateescape characters."""
        count = 0
        data = super().getbuffer()
        try:
            while count < 3:
                char = index - 1 if direction < 0 else index
                if char < 0 or char + 1 >= len(self.offsets):
                    break
                left, right = self.offsets[char:char + 2]
                if right - left != 1 or data[left] < 128:
                    break
                index += direction
                count += 1
        finally:
            data.release()
        return index

    def _refresh_tail(self, file):
        """Validate only the bounded suffix a split UTF-8 append may replace."""
        last = len(self.offsets) - 1
        first = max(0, last - 3)
        data = super().getbuffer()
        try:
            expected = "".join(decode(data[self.offsets[i]:self.offsets[i + 1]])
                               for i in range(first, last))
        finally:
            data.release()
        cookie = file.tell()
        try:
            file.seek(self.cookies[first])
            changed = file.read(3) != expected
        except (OSError, ValueError):
            # A host overwrite can also invalidate an opaque text cookie.
            changed = True
        finally:
            file.seek(cookie)
        return self._refresh(content=True) if changed else file

    def _append(self, file, raw):
        # Only the last 1..3 surrogateescape characters can combine with new
        # bytes to complete a UTF-8 sequence. Never rescan the existing prefix.
        last = len(self.offsets) - 1
        left = self._escape_window(last, -1)
        data = super().getbuffer()
        try:
            prefix = bytes(data[self.offsets[left]:])
        finally:
            data.release()
        text = decode(prefix + raw)
        escaped = "".join(chr(0xdc00 + byte) for byte in prefix)
        repair = left != last and text != escaped + decode(raw)
        if repair:
            start = self.cookies[left]
            file.seek(start)
            file.write(text)
            file.truncate()
            super().seek(self.offsets[left])
            super().truncate()
            del self.offsets[left + 1:]
            del self.cookies[left + 1:]
        else:
            start = file.tell()
            file.write(decode(raw))
        end = file.tell()
        appended = bytearray()
        try:
            file.seek(start)
            while file.tell() != end:
                char = file.read(1)
                if not char:
                    raise OSError("cannot read appended text")
                encoded = encode(char)
                appended.extend(encoded)
                self.offsets.append(self.offsets[-1] + len(encoded))
                self.cookies.append(file.tell())
        finally:
            file.seek(end)
        super().write(appended)
        self.host_cookie = self.host_end = end
        self.text_cache = None
        return len(raw)

    def write(self, raw):
        file = self._refresh(content=False)
        if not raw:
            return 0
        if super().tell() != self.offsets[-1]:
            # Reconstructing an overwrite must never use stale prefix/tail data.
            file = self._refresh(content=True)
        else:
            last = len(self.offsets) - 1
            if (self._escape_window(last, -1) != last
                    or 0x80 <= raw[0] <= 0xbf):
                # A continuation byte may join a host-edited lead byte, even
                # when the cached tail had no escaped bytes before that edit.
                file = self._refresh_tail(file)
        # Content refresh may change both the byte cursor and byte end.
        if super().tell() == self.offsets[-1]:
            return self._append(file, raw)

        # StringIO's pickle state records its configured output newline policy.
        # Only true overwrites need this: append translation is handled directly
        # by the stream, without snapshots or policy introspection.
        state = io.StringIO.__getstate__(file) if isinstance(file, io.StringIO) else None
        newline = state[1] if state is not None else "\n"
        text = decode(raw)
        if newline is None:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        elif newline not in ("", "\n"):
            text = text.replace("\n", newline)
        stored = encode(text)
        position = super().tell()
        left = max(0, bisect.bisect_right(self.offsets, position) - 1)
        right = min(len(self.offsets) - 1,
                    bisect.bisect_left(self.offsets, position + len(stored)))
        left = self._escape_window(left, -1)
        right = self._escape_window(right, 1)
        start, finish = self.offsets[left], self.offsets[right]
        super().write(stored)
        target = super().tell()
        data = super().getvalue()
        patch = decode(data[start:max(finish, target)])
        if len(patch) == right - left:
            # Preserve the untouched tail, especially existing CRLFs. Undo
            # translation only for already-stored CRLFs inside this patch.
            file.seek(self.cookies[left])
            file.write(patch.replace("\r\n", "\n") if newline == "\r\n" else patch)
        elif state is not None:
            # Changing the number of characters requires shifting the tail.
            # StringIO's state restore preserves that stored tail verbatim,
            # including bare LFs and CRLFs, without translating it a second time.
            io.StringIO.__setstate__(file, (decode(data), newline, 0, state[3]))
        else:
            file.seek(0)
            file.write(decode(data))
            file.truncate()
        self._load(file)
        super().seek(target)
        self._sync(file)
        return len(raw)

    def size(self):
        self._refresh()
        return self.offsets[-1]

    def scan_line(self):
        self._refresh()
        position = super().tell()
        data = super().getvalue()[position:position + BUFFER_SIZE]
        newline = data.find(b"\n")
        return newline + 1 if newline >= 0 else -len(data)


def _text_view(file):
    view = _text_views.get(file)
    if view is None or view.closed:
        view = _TextView(file)
        _text_views[file] = view
    return view


def _input_file(ch):
    if isinstance(ch.file, io.TextIOBase) and ch.file.seekable():
        ch.text_input = _text_view(ch.file)
        return ch.text_input
    return ch.file


def _nonblocking(file):
    try:
        return not os.get_blocking(file.fileno())
    except (AttributeError, OSError, ValueError):
        # Embedded BufferedReaders can wrap BytesIO instead of an OS fd.
        return False


def _read_chunk(ch, length):
    file = _input_file(ch)
    if isinstance(file, io.TextIOBase):
        raw = file.read(1)
    else:
        read = getattr(file, "read1", file.read)
        # BufferedReader.read1 turns EAGAIN into b"", losing the distinction
        # from EOF. Its read method retains None for a nonblocking descriptor.
        if isinstance(file, io.BufferedReader) and _nonblocking(file):
            read = file.read
        raw = read(length)
    if raw is None:
        raise CamlError(Sys_blocked_io)
    if isinstance(raw, str):
        raw = encode(raw)
        ch.text_bytes_read += len(raw)
    return raw


@io_operation
def _read(ch, length):
    ch.check(False)
    if not length:
        return b""
    if not ch.pending:
        ch.pending.extend(_read_chunk(ch, length))
    data = bytes(ch.pending[:length])
    del ch.pending[:length]
    return data


def caml_ml_input(ch, data, offset, length):
    _range(data, offset, length, "input")
    raw = _read(ch, length)
    data[offset:offset + len(raw)] = raw
    return len(raw)


def caml_ml_input_char(ch):
    raw = _read(ch, 1)
    if not raw:
        raise CamlError(End_of_file)
    return raw[0]


def caml_ml_input_int(ch):
    raw = bytearray()
    while len(raw) < 4:
        part = _read(ch, 4 - len(raw))
        if not part:
            raise CamlError(End_of_file)
        raw.extend(part)
    return int.from_bytes(raw, "big", signed=True)


@io_operation
def caml_ml_input_scan_line(ch):
    ch.check(False)
    file = _input_file(ch)
    if isinstance(file, _TextView):
        return file.scan_line()
    while True:
        newline = ch.pending.find(b"\n", 0, BUFFER_SIZE)
        if newline >= 0:
            return newline + 1
        if len(ch.pending) >= BUFFER_SIZE:
            return -BUFFER_SIZE
        raw = _read_chunk(ch, BUFFER_SIZE - len(ch.pending))
        if not raw:
            return -len(ch.pending)
        ch.pending.extend(raw)


@io_operation
def caml_ml_pos_in_64(ch):
    ch.check(False)
    file = _input_file(ch)
    position = ch.text_bytes_read if isinstance(file, io.TextIOBase) else file.tell()
    return position - len(ch.pending)


@io_operation
def caml_ml_pos_out_64(ch):
    ch.check(True)
    if isinstance(ch.file, io.TextIOBase):
        if ch.file.seekable() and ch.file.readable():
            return _text_view(ch.file).tell()
        return ch.text_bytes_written
    return ch.file.tell()


@io_operation
def caml_ml_seek_in(ch, position):
    ch.check(False)
    _input_file(ch).seek(position)
    ch.pending.clear()


@io_operation
def caml_ml_seek_out(ch, position):
    ch.check(True)
    file = _text_view(ch.file) if isinstance(ch.file, io.TextIOBase) else ch.file
    file.seek(position)


@io_operation
def caml_ml_channel_size_64(ch):
    ch.check()
    if ch.output:
        ch.file.flush()
    file = ch.file if ch.output else _input_file(ch)
    if isinstance(file, io.TextIOBase) and file.seekable() and file.readable():
        file = _text_view(file)
    if isinstance(file, _TextView):
        return file.size()
    try:
        return os.fstat(file.fileno()).st_size
    except (AttributeError, OSError, ValueError):
        # Memory-backed streams have no descriptor; preserve their byte cursor.
        position = file.tell()
        try:
            return file.seek(0, os.SEEK_END)
        finally:
            file.seek(position)


caml_ml_seek_in_64 = caml_ml_seek_in
caml_ml_seek_out_64 = caml_ml_seek_out


def _int_position(value):
    # OCaml runtime/io.c checks Max_long and raises EOVERFLOW. Our int is
    # signed 32-bit (ADR 0002), independent of Python's host pointer size.
    if value > 0x7fffffff:
        sys_error(os.strerror(errno.EOVERFLOW))
    return value


def caml_ml_pos_in(ch):
    return _int_position(caml_ml_pos_in_64(ch))


def caml_ml_pos_out(ch):
    return _int_position(caml_ml_pos_out_64(ch))


def caml_ml_channel_size(ch):
    return _int_position(caml_ml_channel_size_64(ch))


@io_operation
def caml_ml_set_binary_mode(ch, binary):
    ch.check()
    ch.binary = binary
    if os.name == "nt":
        import msvcrt
        msvcrt.setmode(ch.file.fileno(), os.O_BINARY if binary else os.O_TEXT)


def caml_ml_set_channel_name(ch, name):
    ch.name = name


def caml_input_value(ch):
    invalid("Marshal.input: unsupported by the Python runtime")


def caml_output_value(ch, value, flags):
    invalid("Marshal.output: unsupported by the Python runtime")


def print_string(text):
    # Preserve the M1/M2 entry points, including dynamic capture streams.
    ch = Channel(getattr(sys.stdout, "buffer", sys.stdout))
    ch.output = True
    _write(ch, encode(text))


def print_endline(text):
    print_string(text + "\n")
    flush()


def flush():
    sys.stdout.flush()


caml_print_endline = print_endline


def caml_prerr_endline(text):
    ch = Channel(getattr(sys.stderr, "buffer", sys.stderr))
    ch.output = True
    _write(ch, encode(text + "\n"))
    caml_ml_flush(ch)
