# SPDX-License-Identifier: MIT
"""Exact-name foreign lookup, without Python identifier normalization."""

import builtins as _builtins
import sys as _sys
import types as _types

get_attribute = _builtins.getattr
set_attribute = _builtins.setattr


def get_global(name):
    """Resolve a scope root in the executing caller's globals and builtins."""
    frame = _sys._getframe(1)
    try:
        if name in frame.f_globals:
            return frame.f_globals[name]
        namespace = frame.f_builtins
        # CPython normally exposes a dict even for module-valued __builtins__.
        # Retain module support if another implementation exposes it directly.
        if isinstance(namespace, _types.ModuleType):
            namespace = vars(namespace)
        if name in namespace:
            return namespace[name]
        raise NameError(f"name {name!r} is not defined", name=name)
    finally:
        del frame
