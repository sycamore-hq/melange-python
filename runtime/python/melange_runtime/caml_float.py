# SPDX-License-Identifier: MIT
"""Binary64 operations with OCaml/IEEE exceptional results."""
import math
from .caml_int32 import to_int32


def div(a, b):
    if b != 0.0:
        return a / b
    if math.isnan(a):
        return a + 0.0
    if a == 0.0:
        return -math.nan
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
        # The pinned libm uses positive domain NaNs for these operations;
        # other domain errors produce the negative indefinite NaN.
        return math.nan if fn in (math.acos, math.asin, math.log10) else -math.nan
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
    from .caml_format import float_of_string
    return float_of_string(s)


def add(a, b):
    return a + b


def sub(a, b):
    return a - b


def mul(a, b):
    return a * b


expm1 = lambda a: _math(math.expm1, a)
log1p = lambda a: -math.inf if a == -1.0 else _math(math.log1p, a)
hypot = math.hypot


# C99 libm contracts: domain errors return NaN and overflows return infinity.
acosh = lambda a: _math(math.acosh, a)
asinh = math.asinh
atanh = lambda a: math.copysign(math.inf, a) if abs(a) == 1.0 else _math(math.atanh, a)
cbrt = math.cbrt
cosh = lambda a: _math(math.cosh, a)
sinh = lambda a: math.copysign(_math(math.sinh, abs(a)), a)
tanh = math.tanh
erf = math.erf
erfc = math.erfc
exp2 = lambda a: _math(math.exp2, a)
log2 = lambda a: -math.inf if a == 0.0 else _math(math.log2, a)
frexp = math.frexp
modf = math.modf
nextafter = math.nextafter


def signbit(a):
    return math.copysign(1.0, a) < 0.0


def trunc(a):
    return a if not math.isfinite(a) or a == 0.0 else math.copysign(float(math.trunc(a)), a)


def round(a):
    if not math.isfinite(a) or abs(a) >= 2.0 ** 52:
        return a
    magnitude = abs(a)
    whole = math.floor(magnitude)
    return math.copysign(float(whole + (magnitude - whole >= 0.5)), a)


def ldexp(a, exponent):
    try:
        return math.ldexp(a, exponent)
    except OverflowError:
        return a if not math.isfinite(a) or a == 0.0 else math.copysign(math.inf, a)


def _fma_fallback(a, b, c):
    """One binary64 rounding after exact multiplication and addition."""
    from fractions import Fraction
    # Coordinator decision (NAT-810): use OCaml 5.3 bytecode's first NaN
    # in argument order. IEEE 754 does not specify mixed-NaN selection;
    # ocamlopt can differ. Single-NaN signs remain exact. Select before
    # evaluating an invalid zero-times-infinity product.
    for operand in (a, b, c):
        if math.isnan(operand):
            return operand + 0.0
    if not all(map(math.isfinite, (a, b, c))):
        # An infinite addend dominates a finite exact product, even when
        # separately rounding that product would overflow.
        if math.isfinite(a) and math.isfinite(b) and math.isinf(c):
            return c
        return a * b + c
    exact = Fraction(a) * Fraction(b) + Fraction(c)
    if not exact:
        # Only two negative zero summands produce negative zero in RN mode.
        negative_product_zero = (
            (a == 0.0 or b == 0.0) and signbit(a) != signbit(b))
        return -0.0 if negative_product_zero and c == 0.0 and signbit(c) else 0.0
    try:
        return float(exact)
    except OverflowError:
        return -math.inf if exact < 0 else math.inf


def fma(a, b, c):
    # Keep the bytecode/first-NaN rule on both Python implementations.
    if any(map(math.isnan, (a, b, c))):
        return _fma_fallback(a, b, c)
    native = getattr(math, "fma", None)
    if native is None:
        return _fma_fallback(a, b, c)
    try:
        return native(a, b, c)
    except ValueError:
        # The pinned Linux OCaml libm returns the negative indefinite NaN.
        return -math.nan
    except OverflowError:
        return _fma_fallback(a, b, c)


def hexstring_of_float(a, precision, style):
    from .caml_format import hexstring_of_float as format_hex
    return format_hex(a, precision, style)
