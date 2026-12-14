# SPDX-License-Identifier: MIT
"""Sequential lazy cells shared by compiler expressions and Lazy."""
from . import caml_exceptions as exn

_undefined = exn.nullary(exn.create("CamlinternalLazy.Undefined"))


def register_undefined(value):
    global _undefined
    _undefined = value


def caml_lazy_force(value):
    if not isinstance(value, dict) or "LAZY_DONE" not in value:
        return value
    if value["LAZY_DONE"]:
        return value["VAL"]
    if value.get("_forcing", False):
        raise exn.CamlError(_undefined)
    if "_exception" in value:
        raise value["_exception"]
    value["_forcing"] = True
    try:
        result = value["VAL"]()
    except BaseException as error:
        value["_exception"] = error
        raise
    else:
        value["VAL"] = result
        value["LAZY_DONE"] = True
        return result
    finally:
        value["_forcing"] = False


def caml_lazy_force_val(value):
    return caml_lazy_force(value)


def caml_lazy_is_val(value):
    return not isinstance(value, dict) or "LAZY_DONE" not in value or value["LAZY_DONE"]
