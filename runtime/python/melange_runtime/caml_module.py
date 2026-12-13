# SPDX-License-Identifier: MIT
"""Module-object access through the defining module's export-name allocation."""
from types import SimpleNamespace


def make(export_names, fields, values):
    module = SimpleNamespace(**dict(zip(fields, values, strict=True)))
    module.__melange_export_names = export_names
    return module


def get(module, name):
    try:
        attribute = module.__melange_export_names[name]
    except KeyError:
        raise AttributeError(f"unsupported OCaml module export {name!r}") from None
    return getattr(module, attribute)
