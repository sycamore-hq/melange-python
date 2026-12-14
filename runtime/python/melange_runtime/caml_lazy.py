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


def _raise_cached(value):
    if "_exception_value" in value:
        # Keep OCaml identity, not the Python wrapper and its caller traceback.
        raise exn.CamlError(value["_exception_value"]) from None
    error = value["_foreign_exception"]
    error.__traceback__ = None
    raise error from None


def caml_lazy_force(value):
    if not is_cell(value):
        return value
    if value["LAZY_DONE"]:
        return value["VAL"]
    if value.get("_forcing", False):
        raise exn.CamlError(_undefined)
    if "_exception_value" in value or "_foreign_exception" in value:
        return _raise_cached(value)
    value["_forcing"] = True
    try:
        result = value["VAL"]()
    except exn.CamlError as error:
        value["_exception_value"] = error.value
        value["VAL"] = _FailedThunk()
    except BaseException as error:
        error.__traceback__ = None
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
