# SPDX-License-Identifier: MIT
"""Python adapters for Belt's JavaScript host operations.

Parsing accepts the decimal prefix used by parseInt(s, 10) / parseFloat(s).
Integer results obey the target's signed 32-bit representation.
"""
import math
import random
import re
from . import caml_option, caml_int32, caml_array, caml_block


def mutable_cell(head, tail):
    """Allocate a list block without exposing its fields to Lambda folding."""
    return caml_block.make(0, ("hd", "tl"), (head, tail))


def mutate_tail(cell, tail):
    cell["tl"] = tail


def get_undefined(array, index):
    if not 0 <= index < len(array):
        return caml_option.NONE
    value = array[index]
    return (caml_option.NONE if value is caml_array.UNINITIALIZED
            else caml_option.some(value))


def uninitialized(length):
    if length < 0:
        raise ValueError('negative array length')
    return [caml_array.UNINITIALIZED] * length


def truncate(array, length):
    if length < 0:
        raise ValueError('negative array length')
    del array[length:]
    array.extend([caml_array.UNINITIALIZED] * (length - len(array)))


def copy_array(array):
    return array.copy()


def push(array, value):
    array.append(value)


def random_int(lo, hi):
    """Upstream Js.Math.random_int uses the half-open interval [lo, hi)."""
    return random.randrange(lo, hi)


def to_float(value):
    return float(value)


def to_int(value):
    return caml_int32.to_int32(value)


def parse_int(value):
    match = re.match(r'[+-]?[0-9]+', value.lstrip('\ufeff \t\n\r\v\f\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000'))
    if not match:
        return caml_option.NONE
    # Use binary64 first, as JavaScript parseInt returns a Number.
    return to_int(float(match[0]))


def parse_float(value):
    match = re.match(r'[+-]?(?:Infinity|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)', value.lstrip('\ufeff \t\n\r\v\f\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000'))
    return float(match[0]) if match else caml_option.NONE


def int_string(value):
    return str(value)


def float_string(value):
    if math.isnan(value):
        return 'NaN'
    if math.isinf(value):
        return '-Infinity' if value < 0 else 'Infinity'
    if value == 0:
        return '0'
    text = repr(float(value))
    if 'e' in text:
        mantissa, exponent = text.split('e')
        exp = int(exponent)
        if -6 <= exp < 21:
            from decimal import Decimal
            return format(Decimal(text), 'f')
        return mantissa.removesuffix('.0') + 'e' + ('+' if exp >= 0 else '-') + str(abs(exp))
    return text.removesuffix('.0')
