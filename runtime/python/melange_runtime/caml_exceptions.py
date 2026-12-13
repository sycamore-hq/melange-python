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


_ids = {}


def create(name):
    counter = _ids.get(name, 0) + 1
    _ids[name] = counter
    return f"{name}/{counter}"


# Predefined values have process lifetime. Dynamic declarations are shared only
# while their values are live, so discarded local exceptions can be reclaimed.
_predefined_values = {
    name: Block({"MEL_EXN_ID": name}, tag=0, fields=("MEL_EXN_ID",))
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


FOREIGN_EXN_ID = create("Melange_python.Error")


def internal_to_ocaml_exception(exc):
    if isinstance(exc, CamlError):
        return exc.value
    # Pwrap_exn can normalize an already converted handler value.
    if isinstance(exc, Block) and "MEL_EXN_ID" in exc:
        return exc
    if isinstance(exc, RecursionError):
        return Stack_overflow
    if isinstance(exc, Exception):
        return Block({"MEL_EXN_ID": FOREIGN_EXN_ID, "_1": exc}, tag=0,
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
    if value is None:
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
    """OCaml 5.3 fatal-exception text, using Printexc scalar payload rules."""
    exn_id = exn_value["MEL_EXN_ID"]
    name = re.sub(r"/\d+$", "", exn_id)
    if (exn_id in {"Match_failure", "Assert_failure", "Undefined_recursive_module"}
            and "_1" in exn_value):
        file, line, col = exn_value["_1"]
        return f"{name}({_quoted(file)}, {line}, {col})"
    if exn_id == FOREIGN_EXN_ID:
        error = exn_value["_1"]
        try:
            detail = str(error)
        except Exception:
            detail = "_"
        return f"{name}({type(error).__name__}: {detail})"
    fields = getattr(exn_value, "ocaml_fields", tuple(exn_value))
    payload = [_format_field(exn_value[key]) for key in fields if key != "MEL_EXN_ID"]
    return name + ("(" + ", ".join(payload) + ")" if payload else "")


def handle_uncaught(err):
    """Report a program's uncaught CamlError and exit without a traceback."""
    from .caml_string import encode
    sys.stdout.flush()
    message = f"Fatal error: exception {format_exception(err.value)}\n"
    # Location filenames and foreign messages may contain arbitrary OCaml bytes.
    # Use the binary stream when available; text-only streams remain testable.
    if hasattr(sys.stderr, "buffer"):
        sys.stderr.buffer.write(encode(message))
    else:
        sys.stderr.write(message)
    sys.stderr.flush()
    sys.exit(2)
