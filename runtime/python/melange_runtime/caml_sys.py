# SPDX-License-Identifier: MIT
"""System services for the Python target, with OCaml values and exceptions."""

import os
import signal
import stat
import subprocess
import sys
import time

from . import caml_io, caml_option
from .caml_block import Block
from .caml_exceptions import CamlError, Not_found
from .caml_string import encode, decode, invalid

io_operation = caml_io.io_operation


def _text(value):
    return decode(os.fsencode(value))


@io_operation
def caml_sys_getenv(name):
    try:
        return _text(os.environ[name])
    except KeyError:
        raise CamlError(Not_found) from None


def caml_sys_getenv_opt(name):
    try:
        return caml_option.some(caml_sys_getenv(name))
    except CamlError as error:
        if error.value["MEL_EXN_ID"] != "Not_found":
            raise
        return caml_option.NONE


_argv_source = None
_argv = None


def caml_sys_argv(_unit=None):
    global _argv_source, _argv
    if _argv_source is not sys.argv:
        _argv_source = sys.argv
        _argv = [_text(arg) for arg in sys.argv]
    return _argv


def caml_sys_executable_name(_unit=None):
    return _text(sys.argv[0] if sys.argv else "")


def caml_sys_time(_unit=None):
    return time.process_time()


class _ReentrantExit(BaseException):
    """Private process control; OCaml exception handlers must never catch it."""

    def __init__(self, code):
        self.code = code


_exit_drain_active = False
_exit_drain_depth = 0
_MAX_DIRECT_REENTRANT_EXIT = 32


def exit_with_callbacks(callback, code):
    if _exit_drain_depth >= _MAX_DIRECT_REENTRANT_EXIT:
        raise _ReentrantExit(code)
    from .curry import _1
    _1(callback, None)
    caml_sys_exit(code)


def do_at_exit(callbacks, domain_callback):
    """Preserve bounded direct handlers; trampoline deeper reentrant exits."""
    global _exit_drain_active, _exit_drain_depth
    from .caml_option import NONE, val_from_option
    from .curry import _1

    def snapshot():
        live = callbacks["contents"]
        # Discard completed prefixes without losing registrations that a
        # returning callback added outside an earlier drain snapshot.
        while live != 0 and live["hd"]["contents"] is NONE:
            live = live["tl"]
        callbacks["contents"] = live
        return live

    snapshots = []
    pending_exit = None
    _exit_drain_depth += 1
    depth = _exit_drain_depth
    _exit_drain_active = True
    try:
        try:
            _1(domain_callback, None)
        except _ReentrantExit as request:
            if depth != _MAX_DIRECT_REENTRANT_EXIT:
                raise
            pending_exit = request.code
        snapshots.append(snapshot())
        while snapshots:
            current = snapshots[-1]
            if current == 0:
                snapshots.pop()
                continue
            snapshots[-1] = current["tl"]
            slot = current["hd"]
            callback = slot["contents"]
            slot["contents"] = NONE
            if callback is NONE:
                continue
            try:
                _1(val_from_option(callback), None)
            except _ReentrantExit as request:
                if depth != _MAX_DIRECT_REENTRANT_EXIT:
                    raise
                pending_exit = request.code
                snapshots.append(snapshot())
    finally:
        _exit_drain_depth -= 1
        _exit_drain_active = _exit_drain_depth > 0
    if pending_exit is not None:
        caml_sys_exit(pending_exit)
    flush_exit_streams()


def flush_exit_streams():
    caml_io.flush_all()
    # Also flush output written directly to the host streams.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except (OSError, ValueError):
            pass


def caml_sys_exit(code):
    from . import caml_exceptions
    caml_exceptions._shutdown_finished = True
    flush_exit_streams()
    sys.exit(code)


@io_operation
def caml_sys_open(path, flags, mode):
    bits = 0
    mapping = [os.O_RDONLY, os.O_WRONLY, os.O_APPEND, os.O_CREAT,
               os.O_TRUNC, os.O_EXCL, getattr(os, "O_BINARY", 0),
               getattr(os, "O_TEXT", 0), os.O_NONBLOCK]
    while flags != 0:
        flag = flags["hd"]
        if not 0 <= flag < len(mapping):
            invalid("Sys.open: invalid flag")
        bits |= mapping[flag]
        flags = flags["tl"]
    return os.open(encode(path), bits, mode)


@io_operation
def caml_sys_file_exists(path):
    return os.path.exists(encode(path))


@io_operation
def caml_sys_is_directory(path):
    return stat.S_ISDIR(os.stat(encode(path)).st_mode)


@io_operation
def caml_sys_is_regular_file(path):
    return stat.S_ISREG(os.stat(encode(path)).st_mode)


@io_operation
def caml_sys_remove(path):
    os.remove(encode(path))


@io_operation
def caml_sys_rename(src, dst):
    os.rename(encode(src), encode(dst))


@io_operation
def caml_sys_getcwd(_unit=None):
    return decode(os.getcwdb())


@io_operation
def caml_sys_chdir(path):
    os.chdir(encode(path))


@io_operation
def caml_sys_mkdir(path, mode):
    os.mkdir(encode(path), mode)


@io_operation
def caml_sys_rmdir(path):
    os.rmdir(encode(path))


@io_operation
def caml_sys_read_directory(path):
    return [decode(entry) for entry in os.listdir(encode(path))]


@io_operation
def caml_sys_system_command(command):
    code = subprocess.call(encode(command), shell=True)
    return code if code >= 0 else 255


def caml_sys_os_type(_unit=None):
    return "Win32" if os.name == "nt" else "Unix"


def caml_sys_random_seed(_unit=None):
    raw = os.urandom(16)
    return [int.from_bytes(raw[i:i + 4], "little", signed=True)
            for i in range(0, 16, 4)]


_warnings = False


def caml_ml_runtime_warnings_enabled(_unit=None):
    return _warnings


def caml_ml_enable_runtime_warnings(enabled):
    global _warnings
    _warnings = bool(enabled)


# OCaml's portable negative signal numbers, in runtime/signals.c order.
_signal_names = ("ABRT ALRM FPE HUP ILL INT KILL PIPE QUIT SEGV TERM USR1 USR2 "
                 "CHLD CONT STOP TSTP TTIN TTOU VTALRM PROF BUS POLL SYS TRAP "
                 "URG XCPU XFSZ IO WINCH").split()
_signals = [getattr(signal, "SIG" + name, None) for name in _signal_names]
_handlers = {}


def caml_sys_convert_signal_number(number):
    if number < 0 and -number <= len(_signals):
        result = _signals[-number - 1]
        if result is not None:
            return int(result)
    return number


def caml_sys_rev_convert_signal_number(number):
    # Prefer the later portable name when native constants alias (IO/POLL).
    for index in range(len(_signals) - 1, -1, -1):
        if _signals[index] == number:
            return -1 - index
    return number


@io_operation
def caml_install_signal_handler(number, action):
    native = caml_sys_convert_signal_number(number)
    previous = signal.getsignal(native)
    if action == 0:
        handler = signal.SIG_DFL
    elif action == 1:
        handler = signal.SIG_IGN
    else:
        from .curry import _1
        callback = action["_0"]
        handler = lambda signum, frame: _1(callback, caml_sys_rev_convert_signal_number(signum))
    signal.signal(native, handler)
    old = _handlers.get(native, 1 if previous == signal.SIG_IGN else 0)
    _handlers[native] = action
    return old


def caml_runtime_variant(_unit=None):
    return ""


def caml_runtime_parameters(_unit=None):
    return ""


def big_endian():
    return sys.byteorder == "big"


def backend_type():
    return Block({"TAG": 0, "_0": "Python"}, tag=0, fields=("_0",))
