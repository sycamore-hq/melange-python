# SPDX-License-Identifier: MIT
"""OCaml exception values, generative constructor IDs, and Python boundaries."""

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


_nullary_values = {}


def nullary(exn_id):
    """Reuse a constructor's nullary value, including runtime-raised values.

    Generative declarations have distinct IDs, so this sharing never merges
    exceptions from separate local declarations or functor applications.
    """
    if exn_id not in _nullary_values:
        _nullary_values[exn_id] = Block(
            {"MEL_EXN_ID": exn_id}, tag=0, fields=("MEL_EXN_ID",))
    return _nullary_values[exn_id]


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
