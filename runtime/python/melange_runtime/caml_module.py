# SPDX-License-Identifier: MIT
"""Module-object access through the defining module's export-name allocation."""
from types import ModuleType, SimpleNamespace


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


def _same_signature(module, spec):
    names, exports, _, _, children = spec(module)
    namespace = vars(module)
    return (namespace.get('__melange_export_names') == names
            and namespace.get('__all__') == exports
            and all(name in namespace and _same_signature(namespace[name], child)
                    for name, child in children.items()))


def _complete(module, spec, pending):
    # The temporary prelude implements a supported subset of the real Stdlib
    # signature. Keep that deliberate lookup boundary until M5 replaces it.
    if isinstance(module, ModuleType) and module.__name__ == 'melange_runtime.shim.Stdlib':
        return module
    # An already published exact-signature module needs no completion. This
    # preserves canonical identity through pass-through module expressions.
    if _same_signature(module, spec):
        return module
    # A constrained signature is a view, never permission to modify the source
    # module. Bind resolver closures to the new view before completing children.
    view = _Module()
    names, exports, runtime_fields, aliases, children = spec(view)
    old_names = module.__melange_export_names
    view.__dict__.update({name: getattr(module, old_names[raw])
                          for name, raw in runtime_fields.items()})
    view.__melange_export_names = names
    view.__all__ = exports
    _install(view.__dict__, aliases, pending)
    for name, child in children.items():
        setattr(view, name, _complete(getattr(view, name), child, pending))
    return view


def complete_unit(namespace, aliases, children):
    pending = []
    namespace['__getattr__'] = lambda name: _resolve(namespace, name)
    _install(namespace, aliases, pending)
    for name, child in children.items():
        namespace[name] = _complete(namespace[name], child, pending)
    for target, name in pending:
        if name not in target:
            _resolve(target, name)
