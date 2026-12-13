# SPDX-License-Identifier: MIT
"""Module-object access through the defining module's export-name allocation."""
from types import SimpleNamespace


def make(export_names, fields, values):
    module = _Module(**dict(zip(fields, values, strict=True)))
    module.__melange_export_names = export_names
    return module


def get(module, name):
    try:
        attribute = module.__melange_export_names[name]
    except KeyError:
        raise AttributeError(f"unsupported OCaml module export {name!r}") from None
    return getattr(module, attribute)


def import_unit(name, package):
    """Use the same sibling-first import rule as generated eager imports."""
    from importlib import import_module
    if name == 'Stdlib':
        from .shim import Stdlib
        return Stdlib
    return import_module('.' + name, package) if package else import_module(name)


def current(namespace):
    """Capture the module namespace without requiring a sys.modules entry."""
    return _UnitView(namespace)


class _UnitView:
    def __init__(self, namespace):
        self.namespace = namespace

    def __getattr__(self, name):
        try:
            return self.namespace[name]
        except KeyError:
            return self.namespace['__getattr__'](name)


class _Module(SimpleNamespace):
    def __getattr__(self, name):
        return _resolve(self.__dict__, name)


def _resolve(namespace, name):
    aliases = namespace.get('_mel_aliases', {})
    if name not in aliases:
        raise AttributeError(name)
    resolve, _ = aliases[name]
    value = resolve()
    namespace[name] = value
    return value


def _install(namespace, aliases, pending):
    namespace['_mel_aliases'] = aliases
    for name, (_, eager) in aliases.items():
        if eager:
            pending.append((namespace, name))


def _complete(module, spec, pending):
    # Imported units already publish their defining signature. Preserve their
    # canonical identity and export allocation through restricted signatures.
    if not isinstance(module, _Module):
        return
    names, exports, runtime_fields, aliases, children = spec(module)
    # Snapshot before renaming: erased aliases can change collision allocation.
    old_names = module.__melange_export_names
    values = {name: getattr(module, old_names[raw])
              for name, raw in runtime_fields.items()}
    for old in old_names.values():
        module.__dict__.pop(old, None)
    module.__dict__.update(values)
    module.__melange_export_names = names
    module.__all__ = exports
    _install(module.__dict__, aliases, pending)
    for name, child in children.items():
        _complete(getattr(module, name), child, pending)


def complete_unit(namespace, aliases, children):
    pending = []
    namespace['__getattr__'] = lambda name: _resolve(namespace, name)
    _install(namespace, aliases, pending)
    for name, child in children.items():
        _complete(namespace[name], child, pending)
    for target, name in pending:
        if name not in target:
            _resolve(target, name)
