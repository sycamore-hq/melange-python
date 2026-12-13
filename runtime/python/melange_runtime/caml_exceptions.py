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


def _constant(name):
    return Block({"MEL_EXN_ID": name}, tag=0, fields=("MEL_EXN_ID",))


Not_found = _constant("Not_found")
Failure = _constant("Failure")
Invalid_argument = _constant("Invalid_argument")
Division_by_zero = _constant("Division_by_zero")
End_of_file = _constant("End_of_file")
Match_failure = _constant("Match_failure")
Assert_failure = _constant("Assert_failure")
Stack_overflow = _constant("Stack_overflow")
Sys_error = _constant("Sys_error")
Out_of_memory = _constant("Out_of_memory")
Sys_blocked_io = _constant("Sys_blocked_io")
Undefined_recursive_module = _constant("Undefined_recursive_module")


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
