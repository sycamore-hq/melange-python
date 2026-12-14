# SPDX-License-Identifier: MIT
"""OCaml numeric parsing and single numeric conversion formats."""
import math
import re
import struct
from .caml_block import Block
from .caml_exceptions import CamlError
from .caml_string import invalid


def _failure(name):
    raise CamlError(Block({"MEL_EXN_ID": "Failure", "_1": name}, tag=0,
                          fields=("MEL_EXN_ID", "_1")))


def _int_of_string(s, bits, name):
    try:
        if not s.isascii():
            raise ValueError
        # OCaml requires the first digit immediately after sign/base prefix;
        # underscores are allowed freely only after that digit.
        if not re.fullmatch(r'[+-]?(?:0[xX][0-9a-fA-F][0-9a-fA-F_]*|0[oO][0-7][0-7_]*|0[bB][01][01_]*|0[uU][0-9][0-9_]*|[0-9][0-9_]*)', s):
            raise ValueError
        raw = s.replace("_", "")
        digits = raw.lstrip("+-")
        prefixed = digits[:2].lower() in ("0x", "0o", "0b", "0u")
        base = {"0x": 16, "0o": 8, "0b": 2, "0u": 10}.get(digits[:2].lower(), 10)
        digits = (digits[2:] if prefixed else digits).lstrip("0") or "0"
        # Bound meaningful digits before int(), independently of Python's
        # decimal digit limit. Leading zeroes never cause OCaml overflow.
        if len(digits) > {2: bits, 8: (bits + 2) // 3, 10: 20 if bits == 64 else 10, 16: bits // 4}[base]:
            raise ValueError
        n = int(digits, base)
        if raw.startswith("-"):
            n = -n
        if prefixed:
            if abs(n) > (1 << bits) - 1:
                raise ValueError
        elif not -(1 << (bits - 1)) <= n < (1 << (bits - 1)):
            raise ValueError
        return ((n + (1 << (bits - 1))) % (1 << bits)) - (1 << (bits - 1))
    except ValueError:
        _failure(name)


def int_of_string(s):
    return _int_of_string(s, 32, "int_of_string")


def int32_of_string(s):
    return _int_of_string(s, 32, "Int32.of_string")


def int64_of_string(s):
    return _int_of_string(s, 64, "Int64.of_string")


def _float_of_hex(raw, *, bounded):
    """OCaml 5.3 rounds a bounded significand before binary exponent scaling.

    A leading-space input instead uses strtod's single-rounding path. Keeping
    those paths distinct also reproduces native subnormal double rounding.
    """
    match = re.fullmatch(
        r'([+-]?)0x([0-9a-f]*)(?:\.([0-9a-f]*))?'
        r'(?:p([ \t\n\r\v\f]*[+-]?[0-9]+))?', raw, re.IGNORECASE)
    if match is None:
        raise ValueError
    sign, whole, fraction, exponent = match.groups()
    digits = whole + (fraction or "")
    if not digits:
        raise ValueError
    if not bounded:
        # The C strtod path does not accept whitespace inside an exponent.
        if exponent is not None and exponent != exponent.lstrip():
            raise ValueError
        try:
            return float.fromhex(raw)
        except OverflowError:
            return -math.inf if sign == "-" else math.inf
    significant = digits.lstrip("0")
    # strtol saturates large exponents; avoid Python's decimal digit limit.
    exp_text = (exponent or "0").strip()
    exp_digits = exp_text.lstrip("+-").lstrip("0") or "0"
    magnitude = int(exp_digits) if len(exp_digits) <= 10 else 2147483648
    exp = -magnitude if exp_text.startswith("-") else magnitude
    if exp <= -2147483648:
        value = 0.0
    elif exp >= 2147483647:
        value = math.inf if significant else 0.0
    else:
        # Fifteen hex digits retain at most 60 bits. Fold discarded nonzero
        # digits into a sticky low bit before the first binary64 rounding.
        mantissa = int(significant[:15] or "0", 16)
        tail = significant[15:]
        if any(c != "0" for c in tail):
            mantissa |= 1
        shift = exp - 4 * len(fraction or "") + 4 * len(tail)
        try:
            value = math.ldexp(float(mantissa), shift)
        except OverflowError:
            value = math.inf if mantissa else 0.0
    return -value if sign == "-" else value


def _nan_of_string(raw):
    """C strtod's unsigned numeric payload, saturation, and sign."""
    match = re.fullmatch(r'([+-]?)nan(?:\(([a-z0-9]*)\))?', raw, re.IGNORECASE)
    sign, payload = match.groups()
    bits = 0x7ff8000000000000
    if payload:
        base = 16 if payload.lower().startswith("0x") else 8 if payload.startswith("0") else 10
        digits = payload[2:] if base == 16 else payload
        alphabet = "0123456789abcdef"[:base]
        if digits and all(c.lower() in alphabet for c in digits):
            meaningful = digits.lstrip("0") or "0"
            # C strtoull saturates at UINT64_MAX, then masks the payload.
            number = ((1 << 64) - 1 if len(meaningful) > 64
                      else min(int(meaningful, base), (1 << 64) - 1))
            bits |= number & ((1 << 51) - 1)
    if sign == "-":
        bits |= 1 << 63
    return struct.unpack(">d", bits.to_bytes(8, "big"))[0]


def float_of_string(s):
    try:
        if not s.isascii():
            raise ValueError
        stripped = s.replace("_", "")
        raw = stripped.lstrip(" \t\n\r\v\f")
        if re.match(r'[+-]?0x', raw, re.IGNORECASE):
            return _float_of_hex(raw, bounded=raw == stripped)
        decimal = r'(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
        special = r'(?:inf(?:inity)?|nan(?:\([a-z0-9]*\))?)'
        if not re.fullmatch(r'[+-]?(?:' + decimal + '|' + special + ')', raw, re.IGNORECASE):
            raise ValueError
        if "nan" in raw.lower():
            return _nan_of_string(raw)
        return float(raw)
    except ValueError:
        _failure("float_of_string")


def _format_spec(fmt, conversions, name, *, integer=False):
    length = r"(?:[lnL])?" if integer else "l?"
    pattern = r'%([-+ #0]*)([0-9]*)(?:\.([0-9]*))?' + length + '([' + conversions + '])'
    match = re.fullmatch(pattern, fmt)
    if match is None:
        invalid(name + ": invalid format")
    flags, width, precision, conversion = match.groups()
    return flags, int(width or 0), None if precision is None else int(precision or 0), conversion


def _sign(n, flags):
    if math.copysign(1.0, n) < 0:
        return "-"
    return "+" if "+" in flags else " " if " " in flags else ""


def _pad(prefix, digits, flags, width, zero=False):
    text = prefix + digits
    if "-" in flags:
        return text.ljust(width)
    if zero and "0" in flags:
        return prefix + digits.rjust(max(0, width - len(prefix)), "0")
    return text.rjust(width)


def _format_int(fmt, n, bits):
    flags, width, precision, conversion = _format_spec(fmt, "diuxXo", "format_int", integer=True)
    signed = conversion in "di"
    n = ((n + (1 << (bits - 1))) % (1 << bits)) - (1 << (bits - 1)) if signed else n & ((1 << bits) - 1)
    prefix = _sign(n, flags) if signed else ""
    digits = format(abs(n), {"d": "d", "i": "d", "u": "d", "x": "x", "X": "X", "o": "o"}[conversion])
    if precision == 0 and n == 0:
        digits = ""
    digits = digits.rjust(precision or 0, "0")
    if "#" in flags:
        if conversion == "o" and not digits.startswith("0"):
            digits = "0" + digits
        elif conversion in "xX" and n != 0:
            prefix = "0x" if conversion == "x" else "0X"
    return _pad(prefix, digits, flags, width, zero=precision is None)


def format_int(fmt, n):
    return _format_int(fmt, n, 32)


int32_format = format_int
nativeint_format = format_int


def int64_format(fmt, n):
    return _format_int(fmt, n, 64)


def string_of_int(n):
    return format_int("%d", n)


def _hex_float(n, precision, alternate):
    # float.hex supplies the exact binary64 significand (including subnormal
    # leading 0) and exponent used by C printf on the supported hosts.
    mantissa, exponent = abs(n).hex()[2:].split("p")
    whole, fraction = mantissa.split(".")
    if precision is None:
        fraction = fraction.rstrip("0")
    elif precision < len(fraction):
        # Round at a hexadecimal digit boundary, nearest with ties to even.
        significand = int(whole + fraction, 16)
        divisor = 1 << (4 * (len(fraction) - precision))
        rounded, remainder = divmod(significand, divisor)
        if 2 * remainder > divisor or (2 * remainder == divisor and rounded & 1):
            rounded += 1
        digits = format(rounded, "x").rjust(precision + 1, "0")
        whole = digits[:-precision] if precision else digits
        fraction = digits[-precision:] if precision else ""
    else:
        fraction = fraction.ljust(precision, "0")
    dot = "." if fraction or alternate else ""
    return whole + dot + fraction + "p" + exponent


def format_float(fmt, n):
    flags, width, precision, conversion = _format_spec(fmt, "eEfFgGaA", "format_float")
    # C99 printf treats lowercase l on double conversions as a no-op.
    # Validate first so repeated or unsupported modifiers remain invalid.
    fmt = fmt.replace("l", "")
    if not math.isfinite(n):
        text = "nan" if math.isnan(n) else "inf"
        if conversion.isupper():
            text = text.upper()
        # C printf preserves NaN's sign, and ignores zero padding here.
        return _pad(_sign(n, flags), text, flags, width)
    if conversion in "aA":
        text = _hex_float(n, precision, "#" in flags)
        prefix = "0x"
        if conversion == "A":
            text, prefix = text.upper(), prefix.upper()
        return _pad(_sign(n, flags) + prefix, text, flags, width, zero=True)
    return fmt % n


def compare(a, b):
    return (a > b) - (a < b)


def hexstring_of_float(n, precision, style):
    """Primitive behind %h; style is the OCaml character '+'/' '/'-'."""
    style = chr(style) if isinstance(style, int) else style
    flags = style if style in ("+", " ") else ""
    if not math.isfinite(n):
        return _sign(n, flags) + ("nan" if math.isnan(n) else "infinity")
    return _sign(n, flags) + "0x" + _hex_float(
        n, None if precision < 0 else precision, False)
