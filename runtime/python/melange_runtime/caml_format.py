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
        # OCaml requires the first digit immediately after sign/base prefix;
        # underscores are allowed freely only after that digit.
        if not re.fullmatch(r'[+-]?(?:0[xX][0-9a-fA-F][0-9a-fA-F_]*|0[oO][0-7][0-7_]*|0[bB][01][01_]*|0[uU][0-9][0-9_]*|[0-9][0-9_]*)', s):
            raise ValueError
        raw = s.replace("_", "")
        digits = raw.lstrip("+-")
        prefixed = digits[:2].lower() in ("0x", "0o", "0b", "0u")
        unsigned = digits[:2].lower() == "0u"
        n = int(raw.replace("0u", "").replace("0U", ""), 10 if unsigned or not prefixed else 0)
        if prefixed:
            if abs(n) > (1 << 32) - 1:
                raise ValueError
        elif not -(1 << 31) <= n < (1 << 31):
            raise ValueError
        return to_int32(n)
    except ValueError:
        _failure("int_of_string")


def float_of_string(s):
    try:
        # Native OCaml removes all underscores, then uses strtod syntax:
        # leading ASCII whitespace is accepted; trailing whitespace is not.
        raw = s.replace("_", "").lstrip(" \t\n\r\v\f")
        decimal = r'(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
        hexadecimal = r'0x(?:[0-9a-f]+(?:\.[0-9a-f]*)?|\.[0-9a-f]+)(?:p[+-]?[0-9]+)?'
        special = r'(?:inf(?:inity)?|nan(?:\([a-z0-9]*\))?)'
        if not re.fullmatch(r'[+-]?(?:' + decimal + '|' + hexadecimal + '|' + special + ')', raw, re.IGNORECASE):
            raise ValueError
        if "nan" in raw.lower():
            return math.copysign(math.nan, -1.0 if raw.startswith("-") else 1.0)
        try:
            return float.fromhex(raw) if '0x' in raw.lower() else float(raw)
        except OverflowError:
            return -math.inf if raw.startswith("-") else math.inf
    except ValueError:
        _failure("float_of_string")


def format_int(fmt, n):
    if fmt[-1] in "uxXo":
        n &= 0xffffffff
    if fmt[-1] == "o" and "#" in fmt:
        # Python uses 0o; C/OCaml instead adds one leading zero, only if
        # precision has not already supplied it. Apply width afterwards.
        match = re.fullmatch(r'%([-+ #0]*)([0-9]*)(?:\.([0-9]+))?o', fmt)
        flags, width, precision = match.groups()
        digits = format(n, "o")
        digits = digits.rjust(int(precision or 0), "0")
        if not digits.startswith("0"):
            digits = "0" + digits
        pad = "0" if "0" in flags and "-" not in flags and precision is None else " "
        return digits.ljust(int(width or 0)) if "-" in flags else digits.rjust(int(width or 0), pad)
    return fmt % n


def format_float(fmt, n):
    if not math.isfinite(n):
        match = re.fullmatch(r'%([-+ #0]*)([0-9]*)(?:\.([0-9]+))?([eEfFgGaA])', fmt)
        flags, width, _, conversion = match.groups()
        text = "nan" if math.isnan(n) else "inf"
        if conversion.isupper():
            text = text.upper()
        # Native C printf preserves the sign bit even on NaN.
        if math.copysign(1.0, n) < 0:
            text = "-" + text
        elif "+" in flags:
            text = "+" + text
        elif " " in flags:
            text = " " + text
        width = int(width or 0)
        return text.ljust(width) if "-" in flags else text.rjust(width)
    return fmt % n


def compare(a, b):
    return (a > b) - (a < b)
