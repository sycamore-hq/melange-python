# SPDX-License-Identifier: MIT
"""Module-object access through the defining module's export-name allocation."""
from types import ModuleType, SimpleNamespace


def make(export_names, fields, values):
    fields = tuple(fields)
    module = _Module(**dict(zip(fields, values, strict=True)))
    module._mel_runtime_fields = fields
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
    resolve, _, _ = aliases[name]
    value = resolve()
    namespace[name] = value
    return value


def _install(namespace, aliases, pending):
    namespace['_mel_aliases'] = aliases
    for name, (_, eager, _) in aliases.items():
        if eager:
            pending.append((namespace, name))


def _same_signature(module, spec):
    names, exports, fields, _, children = spec(module)
    namespace = vars(module)
    return (namespace.get('__melange_export_names') == names
            and namespace.get('__all__') == exports
            and namespace.get('_mel_runtime_fields') == tuple(fields)
            and all(name in namespace and _same_signature(namespace[name], child)
                    for name, child in children.items()))


def _spec_key(module, spec):
    # Resolver closures differ between exports even when their public signatures
    # agree. Compare their normalized module paths without resolving any alias.
    names, exports, fields, aliases, children = spec(module)
    return (tuple(sorted(names.items())), tuple(exports), tuple(sorted(fields.items())),
            tuple(sorted((name, path) for name, (_, _, path) in aliases.items())),
            tuple(sorted((name, _spec_key(module, child)) for name, child in children.items())))


def _extent(key):
    _, exports, _, _, children = key
    return len(exports) + sum(_extent(child) for _, child in children)


def _plan(module, spec, plans):
    key = _spec_key(module, spec)
    previous = plans.get(id(module))
    if previous is None or _extent(key) > _extent(previous[1]):
        plans[id(module)] = (module, key)
    _, _, fields, _, children = spec(module)
    old_names = module.__melange_export_names
    namespace = vars(module)
    for name, child in children.items():
        attribute = old_names.get(fields[name])
        if attribute in namespace:
            _plan(namespace[attribute], child, plans)


def _additive(module, spec, plans):
    if isinstance(module, ModuleType) and module.__name__ == 'melange_runtime.shim.Stdlib':
        return True
    key = _spec_key(module, spec)
    namespace = vars(module)
    if not isinstance(module, _Module):
        return _same_signature(module, spec)
    if '_mel_published_spec' in namespace:
        return namespace['_mel_published_spec'] == key
    # Consider every export before publishing anything. A narrow view processed
    # first must not seal a raw object whose full signature still has aliases.
    if plans.get(id(module), (None, None))[1] != key:
        return False
    _, _, fields, aliases, children = spec(module)
    existing = {name for name in namespace
                if not name.startswith('_mel_')
                and name not in ('__melange_export_names', '__all__')}
    old_names = module.__melange_export_names
    if not existing.issubset(fields) or existing.intersection(aliases):
        return False
    if any(old_names.get(raw) != name or name not in namespace
           for name, raw in fields.items()):
        return False
    return all(_additive(namespace[name], child, plans)
               for name, child in children.items())


def _complete(module, spec, pending, memo, plans):
    # The temporary prelude implements a supported subset of the real Stdlib
    # signature. Keep that deliberate lookup boundary until M5 replaces it.
    if isinstance(module, ModuleType) and module.__name__ == 'melange_runtime.shim.Stdlib':
        return module
    signature = _spec_key(module, spec)
    key = (id(module), signature)
    if key in memo:
        return memo[key][1]
    published = vars(module).get('_mel_published_spec')
    if ((isinstance(module, _Module) and published == signature)
            or (not isinstance(module, _Module) and _same_signature(module, spec))):
        memo[key] = (module, module)
        return module
    # Enrich local raw objects only when every existing field survives unchanged.
    # Captured first-class values then retain their identity. Constraints on a
    # sealed object, and any narrowing/renaming, always receive a fresh view.
    view = module if _additive(module, spec, plans) else _Module()
    memo[key] = (module, view)  # Strong source reference prevents id reuse.
    names, exports, runtime_fields, aliases, children = spec(view)
    old_names = module.__melange_export_names
    values = {name: getattr(module, old_names[raw])
              for name, raw in runtime_fields.items()}
    view.__dict__.update(values)
    view.__melange_export_names = names
    view.__all__ = exports
    view._mel_runtime_fields = tuple(runtime_fields)
    view._mel_published_spec = signature
    _install(view.__dict__, aliases, pending)
    for name, child in children.items():
        setattr(view, name, _complete(getattr(view, name), child, pending, memo, plans))
    return view


def complete_unit(namespace, aliases, children):
    pending = []
    memo = {}
    plans = {}
    for name, child in children.items():
        _plan(namespace[name], child, plans)
    namespace['__getattr__'] = lambda name: _resolve(namespace, name)
    _install(namespace, aliases, pending)
    for name, child in children.items():
        namespace[name] = _complete(namespace[name], child, pending, memo, plans)
    for target, name in pending:
        if name not in target:
            _resolve(target, name)
