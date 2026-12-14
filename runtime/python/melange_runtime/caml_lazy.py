# SPDX-License-Identifier: MIT
"""Sequential lazy cells shared by compiler expressions and Lazy."""
from . import caml_exceptions as exn

_undefined = exn.nullary(exn.create("CamlinternalLazy.Undefined"))


def register_undefined(value):
    global _undefined
    _undefined = value


class _FailedThunk:
    """A distinct opaque closure shape without the original thunk's captures."""

    def __call__(self):
        raise AssertionError("cached lazy failure must use its exception payload")


def is_cell(value):
    return isinstance(value, dict) and "LAZY_DONE" in value and "VAL" in value


def unwrap_forward(value):
    """Follow forced cells iteratively, rejecting malformed forwarding cycles."""
    seen = set()
    while is_cell(value) and value["LAZY_DONE"]:
        if id(value) in seen:
            from .caml_string import invalid
            invalid("cyclic lazy value")
        seen.add(id(value))
        value = value["VAL"]
    return value


def from_fun(thunk):
    from .caml_block import Block
    return Block({"LAZY_DONE": False, "VAL": thunk, "_unit_thunk": True},
                 tag=246, fields=("LAZY_DONE", "VAL"))


def _detach_exception_graph(error):
    """Drop frames from all retained causes, contexts and exception-group leaves."""
    pending, seen = [error], set()
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        current.__traceback__ = None
        for child in (current.__cause__, current.__context__):
            if child is not None:
                pending.append(child)
        if isinstance(current, BaseExceptionGroup):
            pending.extend(current.exceptions)
        if isinstance(current, exn.CamlError):
            value = current.value
            if value.get("MEL_EXN_ID") == exn.PY_EXN_ERROR_ID:
                child = value.get("_1")
                if isinstance(child, BaseException):
                    pending.append(child)


def _raise_cached(value):
    if "_exception_value" in value:
        # Keep OCaml identity, not the Python wrapper and its caller traceback.
        raise exn.CamlError(value["_exception_value"]) from None
    error = value["_foreign_exception"]
    _detach_exception_graph(error)
    raise error


def caml_lazy_force(value):
    if not is_cell(value):
        return value
    if value["LAZY_DONE"]:
        return value["VAL"]
    if value.get("_forcing", False):
        raise exn.CamlError(_undefined)
    if "_exception_value" in value or "_foreign_exception" in value:
        return _raise_cached(value)
    from .caml_sys import _ReentrantExit
    value["_forcing"] = True
    try:
        if value.get("_unit_thunk", False):
            from .curry import _1
            result = _1(value["VAL"], None)
        else:
            result = value["VAL"]()
    except (SystemExit, _ReentrantExit):
        # Process control never becomes a cached lazy failure. The finally
        # clause clears forcing state and the original thunk remains available.
        raise
    except exn.CamlError as error:
        _detach_exception_graph(error)
        value["_exception_value"] = error.value
        value["VAL"] = _FailedThunk()
    except BaseException as error:
        _detach_exception_graph(error)
        value["_foreign_exception"] = error
        value["VAL"] = _FailedThunk()
    else:
        value["VAL"] = result
        value["LAZY_DONE"] = True
        return result
    finally:
        value["_forcing"] = False
    # Raise outside the handler so __context__ cannot retain the failed thunk.
    return _raise_cached(value)


def caml_lazy_force_val(value):
    return caml_lazy_force(value)


def caml_lazy_is_val(value):
    return not isinstance(value, dict) or "LAZY_DONE" not in value or value["LAZY_DONE"]
