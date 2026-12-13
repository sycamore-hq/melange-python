# SPDX-License-Identifier: MIT
"""Apply OCaml functions with exact, partial, or excess positional arguments.

Generated functions carry a fixed, nonnegative integer ``_arity``. For foreign
callables we use inspect.signature: curry until required positional parameters
are supplied, accept optional positional parameters when supplied, and use their
defaults otherwise. Variadic and required keyword-only signatures are rejected.
"""

import inspect

_MISSING = object()


def _arity(f, supplied):
    if not callable(f):
        raise TypeError("curry: expected a callable")
    arity = getattr(f, "_arity", _MISSING)
    if arity is not _MISSING:
        if type(arity) is not int or arity < 0:
            raise TypeError("curry: _arity must be a nonnegative integer")
        return arity
    try:
        parameters = inspect.signature(f).parameters.values()
    except (TypeError, ValueError) as error:
        raise TypeError("curry: cannot determine callable arity") from error
    required = total = 0
    for p in parameters:
        if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD):
            total += 1
            required += p.default is p.empty
        elif p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) or (
            p.kind == p.KEYWORD_ONLY and p.default is p.empty
        ):
            raise TypeError("curry: unsupported variadic or required keyword-only signature")
    return max(required, min(supplied, total))


def app(f, args):
    """Apply args, iterating through returned functions on over-application."""
    args = tuple(args)
    offset = 0
    while True:
        # Dispatch against the original callable, whose optional positional
        # capacity is not captured by a partial's remaining required _arity.
        # Unwrapping also flattens chained partials without recursive calls.
        if isinstance(f, _Partial):
            args = f.args + args[offset:]
            offset = 0
            f = f.function
            continue
        count = len(args) - offset
        arity = _arity(f, count)
        if count == arity:
            return f(*args[offset:])
        if count < arity:
            return _Partial(f, args[offset:], arity - count)
        f = f(*args[offset:offset + arity])
        offset += arity


class _Partial:
    def __init__(self, function, args, remaining):
        self.function = function
        self.args = args
        self._arity = remaining

    def __call__(self, *args):
        return app(self.function, self.args + args)


def _1(f, a):
    return app(f, (a,))


def _2(f, a, b):
    return app(f, (a, b))


def _3(f, a, b, c):
    return app(f, (a, b, c))


def _4(f, a, b, c, d):
    return app(f, (a, b, c, d))


def _5(f, a, b, c, d, e):
    return app(f, (a, b, c, d, e))


def _6(f, a, b, c, d, e, g):
    return app(f, (a, b, c, d, e, g))


def _7(f, a, b, c, d, e, g, h):
    return app(f, (a, b, c, d, e, g, h))


def _8(f, a, b, c, d, e, g, h, i):
    return app(f, (a, b, c, d, e, g, h, i))
