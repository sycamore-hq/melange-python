# SPDX-License-Identifier: MIT
"""Binary64 operations with OCaml/IEEE exceptional results."""
import math
from .caml_int32 import to_int32


def div(a, b):
    if b != 0.0:
        return a / b
    if a == 0.0 or math.isnan(a):
        return math.nan
    return math.copysign(math.inf, math.copysign(1.0, a) * math.copysign(1.0, b))


def of_int(a):
    return float(a)


def to_int(a):
    # Melange's ToInt32 convention: nonfinite inputs become zero.
    return to_int32(math.trunc(a)) if math.isfinite(a) else 0


def compare(a, b):
    if math.isnan(a):
        return 0 if math.isnan(b) else -1
    if math.isnan(b):
        return 1
    return (a > b) - (a < b)


def classify(a):
    if math.isnan(a):
        return 4
    if math.isinf(a):
        return 3
    if a == 0.0:
        return 2
    return 1 if abs(a) < 2.2250738585072014e-308 else 0


def _math(fn, *args):
    try:
        return fn(*args)
    except ValueError:
        return math.nan
    except OverflowError:
        return math.inf


def sqrt(a):
    return _math(math.sqrt, a)


def power(a, b):
    if a == 0.0 and b < 0:
        return math.copysign(math.inf, a) if b.is_integer() and int(b) % 2 else math.inf
    result = _math(math.pow, a, b)
    if math.isinf(result) and a < 0 and b.is_integer() and int(b) % 2:
        return -math.inf
    return result


def fmod(a, b):
    return _math(math.fmod, a, b)


copysign = math.copysign
abs = math.fabs
ceil = lambda a: a if not math.isfinite(a) or a == 0.0 else math.copysign(float(math.ceil(a)), a)
floor = lambda a: a if not math.isfinite(a) or a == 0.0 else float(math.floor(a))


def log(a):
    return -math.inf if a == 0.0 else _math(math.log, a)


def log10(a):
    return -math.inf if a == 0.0 else _math(math.log10, a)


def exp(a):
    return _math(math.exp, a)


def sin(a):
    return _math(math.sin, a)


def cos(a):
    return _math(math.cos, a)


def tan(a):
    return _math(math.tan, a)


asin = lambda a: _math(math.asin, a)
acos = lambda a: _math(math.acos, a)
atan = math.atan
atan2 = math.atan2


def of_string(s):
    try:
        return float.fromhex(s) if '0x' in s.lower() else float(s)
    except OverflowError:
        return -math.inf if s.startswith('-') else math.inf


def add(a, b):
    return a + b


def sub(a, b):
    return a - b


def mul(a, b):
    return a * b


expm1 = lambda a: _math(math.expm1, a)
log1p = lambda a: -math.inf if a == -1.0 else _math(math.log1p, a)
hypot = math.hypot
