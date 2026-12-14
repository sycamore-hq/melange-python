# SPDX-License-Identifier: MIT
"""OCaml exception values, generative constructor IDs, and Python boundaries."""

import re
import sys
from weakref import WeakValueDictionary

from .caml_block import Block


class CamlError(Exception):
    def __init__(self, value):
        self.value = value
        super().__init__(value["MEL_EXN_ID"])

    @property
    def exn(self):
        return self.value


_exit_created = False
# OCaml 5.3 predefined extension IDs; dynamic IDs increase globally.
_constructor_ordinals = {
    name: -i for i, name in enumerate((
        "Out_of_memory", "Sys_error", "Failure", "Invalid_argument",
        "End_of_file", "Division_by_zero", "Not_found", "Match_failure",
        "Stack_overflow", "Sys_blocked_io", "Assert_failure",
        "Undefined_recursive_module"), 1)
}
_constructor_ordinals["Stdlib.Exit/1"] = 0
_next_constructor_ordinal = 1


class _ExnId(str):
    """String-compatible identity; ordinal storage follows the ID's lifetime."""
    __slots__ = ("_ordinal", "__weakref__")

    def __new__(cls, name, ordinal):
        value = super().__new__(cls, name)
        value._ordinal = ordinal
        return value


# These fixed IDs are also Object_tag slots when exported as module fields.
_predefined_ids = {
    name: _ExnId(name, ordinal)
    for name, ordinal in _constructor_ordinals.items()
}


def constructor_id(exn_id):
    """Identity ordinal shared by comparison and future exn_slot_id support.

    Dynamic IDs must come from create(), retaining their private ordinal.
    Only the fixed predefined string IDs need a process-global lookup table.
    """
    if isinstance(exn_id, _ExnId):
        return exn_id._ordinal
    return _constructor_ordinals[exn_id]


def create(name):
    global _next_constructor_ordinal, _exit_created
    if name == "Stdlib.Exit" and not _exit_created:
        _exit_created = True
        return _predefined_ids["Stdlib.Exit/1"]
    ordinal = _next_constructor_ordinal
    _next_constructor_ordinal += 1
    # One process-wide counter avoids retaining names of discarded local
    # constructors. The private suffix is not part of Printexc's public name.
    return _ExnId(f"{name}/{ordinal}", ordinal)


# Predefined values have process lifetime. Dynamic declarations are shared only
# while their values are live, so discarded local exceptions can be reclaimed.
_predefined_values = {
    name: Block({"MEL_EXN_ID": _predefined_ids[name]}, tag=0, fields=("MEL_EXN_ID",))
    for name in (
        "Not_found", "Failure", "Invalid_argument", "Division_by_zero",
        "End_of_file", "Match_failure", "Assert_failure", "Stack_overflow",
        "Sys_error", "Out_of_memory", "Sys_blocked_io", "Undefined_recursive_module",
    )
}
_nullary_values = WeakValueDictionary()


def nullary(exn_id):
    """Reuse a constructor's nullary value, including runtime-raised values.

    Generative declarations have distinct IDs, so this sharing never merges
    exceptions from separate local declarations or functor applications.
    """
    exn_id = _predefined_ids.get(exn_id, exn_id)
    value = _predefined_values.get(exn_id)
    if value is not None:
        return value
    value = _nullary_values.get(exn_id)
    if value is None:
        value = Block({"MEL_EXN_ID": exn_id}, tag=0, fields=("MEL_EXN_ID",))
        _nullary_values[exn_id] = value
    return value


Not_found = nullary("Not_found")
Failure = nullary("Failure")
Invalid_argument = nullary("Invalid_argument")
Division_by_zero = nullary("Division_by_zero")
End_of_file = nullary("End_of_file")
Match_failure = nullary("Match_failure")
Assert_failure = nullary("Assert_failure")
Stack_overflow = nullary("Stack_overflow")
Sys_error = nullary("Sys_error")
Out_of_memory = nullary("Out_of_memory")
Sys_blocked_io = nullary("Sys_blocked_io")
Undefined_recursive_module = nullary("Undefined_recursive_module")


def builtin_id(name):
    return globals()[name]["MEL_EXN_ID"]


PY_EXN_ERROR_ID = create("Py.Exn.Error")
COMPILED_MODULE_MARKER = object()


def foreign_error(exc):
    """Wrap foreign exceptions; retain OCaml callback recursion exhaustion."""
    if isinstance(exc, RecursionError) and _ocaml_recursion_origin(exc):
        return CamlError(Stack_overflow)
    return CamlError(Block({"MEL_EXN_ID": PY_EXN_ERROR_ID, "_1": exc}, tag=0,
                           fields=("MEL_EXN_ID", "_1")))


def _ocaml_recursion_origin(exc):
    """Find authenticated OCaml callbacks anywhere in the Python traceback."""
    tb = exc.__traceback__
    frame = None
    try:
        while tb is not None:
            frame = tb.tb_frame
            # Guards live in caml_ffi, so even reused foreign tracebacks
            # contain compiled frames only when a real callback ran.
            if (frame.f_globals.get("__melange_compiled__")
                    is COMPILED_MODULE_MARKER):
                return True
            tb = tb.tb_next
        return False
    finally:
        # Never retain the callback's locals or traceback via inspection.
        del frame, tb


def python_exception_name(exc):
    return type(exc).__name__


def python_exception_message(exc):
    try:
        detail = str(exc)
    except Exception:
        detail = "_"
    # Canonical ADR 0002 text: retain surrogateescaped bytes, escape other
    # lone surrogates so formatting can never mask the original exception.
    detail = ''.join(f"\\u{ord(c):04x}"
                   if 0xd800 <= ord(c) <= 0xdfff
                   and not 0xdc80 <= ord(c) <= 0xdcff else c
                   for c in detail)
    return detail.encode('utf-8', 'surrogateescape').decode('utf-8', 'surrogateescape')


def internal_to_ocaml_exception(exc):
    if isinstance(exc, CamlError):
        return exc.value
    # Pwrap_exn can normalize an already converted handler value.
    if isinstance(exc, Block) and "MEL_EXN_ID" in exc:
        return exc
    if isinstance(exc, RecursionError):
        return Stack_overflow
    if isinstance(exc, Exception):
        return Block({"MEL_EXN_ID": PY_EXN_ERROR_ID, "_1": exc}, tag=0,
                     fields=("MEL_EXN_ID", "_1"))
    # Preserve process-control exceptions even for direct helper calls.
    raise exc


def _quoted(value):
    """OCaml %S: escape the encoded bytes, never Python Unicode code points."""
    from .caml_string import encode
    escapes = {34: '\\"', 92: "\\\\", 10: "\\n", 9: "\\t", 13: "\\r", 8: "\\b"}
    return '"' + ''.join(escapes.get(byte, chr(byte) if 32 <= byte <= 126
                                      else f"\\{byte:03d}")
                         for byte in encode(value)) + '"'


def _format_field(value):
    from .caml_option import NONE
    from .caml_polyvar import _PolyTag
    if type(value) is _PolyTag:
        return str(value.ocaml_hash)
    if value is None or value is NONE:
        return "0"  # OCaml unit is an immediate zero.
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _quoted(value)
    if isinstance(value, float):
        from .caml_format import format_float
        text = format_float("%.12g", value)
        return text + "." if all(c in "-0123456789" for c in text) else text
    return "_"


def format_exception(exn_value):
    """The default OCaml 5.3 Printexc.to_string (without registered printers)."""
    exn_id = exn_value["MEL_EXN_ID"]
    name = re.sub(r"/\d+$", "", exn_id)
    if exn_id == "Out_of_memory":
        return "Out of memory"
    if exn_id == "Stack_overflow":
        return "Stack overflow"
    locations = {
        "Match_failure": (5, "Pattern matching failed"),
        "Assert_failure": (6, "Assertion failed"),
        "Undefined_recursive_module": (6, "Undefined recursive module"),
    }
    if (exn_id in locations
            and "_1" in exn_value):
        file, line, col = exn_value["_1"]
        width, message = locations[exn_id]
        # OCaml's location format uses %s for the filename, not %S.
        return (f'File "{file}", line {line}, characters {col}-{col + width}: '
                f'{message}')
    if exn_id == PY_EXN_ERROR_ID:
        error = exn_value["_1"]
        detail = python_exception_message(error)
        return f"{name}({type(error).__name__}: {detail})"
    fields = getattr(exn_value, "ocaml_fields", tuple(exn_value))
    payload = [_format_field(exn_value[key]) for key in fields if key != "MEL_EXN_ID"]
    return name + ("(" + ", ".join(payload) + ")" if payload else "")


def _uncaught_message(value):
    printer = _named_values.get("Printexc.to_string")
    if printer is not None:
        try:
            from .curry import _1
            text = _1(printer, value)
            if isinstance(text, str):
                return text
        except Exception:
            pass
    return format_exception(value)


_shutdown_finished = False


def _drain_before_uncaught():
    global _shutdown_finished
    if _shutdown_finished:
        return
    try:
        callback = _named_values.get("Pervasives.do_at_exit")
        if callback is not None:
            from .curry import _1
            try:
                _1(callback, None)
            except SystemExit:
                raise
            except BaseException:
                # A secondary shutdown failure must not replace the original.
                pass
    finally:
        _shutdown_finished = True


def _report_caml_uncaught(err):
    from .caml_string import encode
    sys.stdout.flush()
    message = f"Fatal error: exception {_uncaught_message(err.value)}\n"
    if hasattr(sys.stderr, "buffer"):
        sys.stderr.buffer.write(encode(message))
    else:
        sys.stderr.write(message)
    sys.stderr.flush()


def _exit_status(code):
    if code is None:
        return 0
    if isinstance(code, int):
        return code
    print(code, file=sys.stderr)
    return 1


def _fatal_shutdown(error, raw_reporter=None):
    """Retry callbacks before choosing or reporting either failure kind."""
    from . import caml_sys
    try:
        _drain_before_uncaught()
        if isinstance(error, CamlError):
            _report_caml_uncaught(error)
            status = 2
        else:
            if raw_reporter is None:
                import traceback
                traceback.print_exception(error, file=sys.stderr)
            else:
                raw_reporter(type(error), error, error.__traceback__)
            status = 1
    except SystemExit as control:
        status = _exit_status(control.code)
    caml_sys.flush_exit_streams()
    return status


def handle_uncaught(err):
    """The generated entry-point boundary shares the fatal-shutdown sequence."""
    sys.exit(_fatal_shutdown(err))


_prior_excepthook = None
_excepthook_installed = False


def _shutdown_excepthook(kind, error, tb):
    if "Pervasives.do_at_exit" not in _named_values:
        prior = _prior_excepthook or sys.__excepthook__
        return prior(kind, error, tb)
    error.__traceback__ = tb
    prior = _prior_excepthook or sys.__excepthook__
    status = _fatal_shutdown(error, raw_reporter=prior)
    # sys.excepthook's return value cannot override CPython's default status 1.
    # This boundary must preserve callback exit codes and OCaml's status 2.
    import os
    os._exit(status)


def caml_exn_slot_id(value):
    return constructor_id(value["MEL_EXN_ID"])


def caml_exn_slot_name(value):
    return re.sub(r"/\d+$", "", value["MEL_EXN_ID"])


def caml_exn_fields(value):
    fields = getattr(value, "ocaml_fields", tuple(value))
    payload = [_format_field(value[key]) for key in fields if key != "MEL_EXN_ID"]
    return "(" + ", ".join(payload) + ")" if payload else ""


_backtrace_enabled = False
_named_values = {}


def caml_backtrace_status(_unit=None):
    return _backtrace_enabled


def caml_record_backtrace(enabled):
    global _backtrace_enabled
    _backtrace_enabled = bool(enabled)


def caml_get_exception_raw_backtrace(_unit=None):
    return ()


def caml_get_current_callstack(_depth):
    return ()


def caml_restore_raw_backtrace(_exception, _backtrace):
    return None


def caml_convert_raw_backtrace(_backtrace):
    return []


def caml_raw_backtrace_slot(_backtrace, _index):
    raise CamlError(Block({"MEL_EXN_ID": builtin_id("Invalid_argument"),
                           "_1": "Printexc.get_raw_backtrace_slot"}, tag=0,
                          fields=("MEL_EXN_ID", "_1")))


def caml_raw_backtrace_next_slot(_slot):
    from .caml_option import NONE
    return NONE


def caml_ml_debug_info_status(_unit=None):
    return 0


def caml_register_named_value(name, value):
    _named_values[name] = value
    if name == "Pervasives.do_at_exit":
        global _prior_excepthook, _excepthook_installed
        import atexit
        if not _excepthook_installed:
            _prior_excepthook = sys.excepthook
            sys.excepthook = _shutdown_excepthook
            _excepthook_installed = True
        atexit.register(_run_at_exit, value)


def _run_at_exit(callback):
    # CPython ignores exceptions in atexit callbacks, so non-normal termination
    # uses the same retry-before-report sequence as sys.excepthook.
    global _shutdown_finished
    if _shutdown_finished:
        return
    from . import caml_sys, curry
    status = None
    try:
        curry._1(callback, None)
    except SystemExit as control:
        status = _exit_status(control.code)
    except BaseException as error:
        status = _fatal_shutdown(error)
    finally:
        _shutdown_finished = True
        caml_sys.flush_exit_streams()
    if status is not None:
        import os
        os._exit(status)
