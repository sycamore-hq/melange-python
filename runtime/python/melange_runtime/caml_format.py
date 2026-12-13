# SPDX-License-Identifier: MIT
"""M2 numeric parsing and single numeric conversion formats."""
import math
import re
from .caml_int32 import to_int32
from .caml_block import Block
from .caml_exceptions import CamlError


def _failure(name):
    raise CamlError(Block({"MEL_EXN_ID": "Failure", "_1": name}, tag=0,
                          fields=("MEL_EXN_ID", "_1")))


def int_of_string(s):
    try:
        raw = s.replace("_", "")
        if not re.fullmatch(r'[+-]?(?:0[xX][0-9a-fA-F]+|0[oO][0-7]+|0[bB][01]+|0[uU][0-9]+|[0-9]+)', raw):
            raise ValueError
        digits = raw.lstrip("+-")
        prefixed = digits[:2].lower() in ("0x", "0o", "0b", "0u")
        unsigned = digits[:2].lower() == "0u"
        n = int(raw.replace("0u", "").replace("0U", ""), 10 if unsigned or not prefixed else 0)
        if n < -(1 << 31) or n > ((1 << 32) - 1 if prefixed else (1 << 31) - 1):
            raise ValueError
        return to_int32(n)
    except ValueError:
        _failure("int_of_string")


def float_of_string(s):
    try:
        raw = s.replace("_", "")
        if not raw or raw != raw.strip():
            raise ValueError
        return float.fromhex(raw) if '0x' in raw.lower() else float(raw)
    except OverflowError:
        return -math.inf if s.startswith("-") else math.inf
    except ValueError:
        _failure("float_of_string")


def format_int(fmt, n):
    if fmt[-1] in "uxXo":
        n &= 0xffffffff
    return fmt % n


def format_float(fmt, n):
    # C printf spells these independently of the NaN sign bit.
    if math.isnan(n):
        return "nan"
    return fmt % n


def compare(a, b):
    return (a > b) - (a < b)
