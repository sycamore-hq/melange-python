# SPDX-License-Identifier: MIT
"""Exact-name foreign lookup, without Python identifier normalization."""

import builtins as _builtins

get_attribute = _builtins.getattr
set_attribute = _builtins.setattr


def global_value(namespace, name):
    """Resolve an explicit FFI scope root in module globals, then builtins."""
    if name in namespace:
        return namespace[name]
    if name in _builtins.__dict__:
        return _builtins.__dict__[name]
    raise NameError(f"name {name!r} is not defined", name=name)
