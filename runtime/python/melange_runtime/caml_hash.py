# SPDX-License-Identifier: MIT
"""Deterministic MurmurHash3 structural hashing with OCaml queue bounds.

ADR 0002 erases some type distinctions (Some payloads, integer widths and float
arrays). Hash their runtime representation consistently; native hash numbers
are matched where that representation retains the native shape. Forced lazy cells
are transparent; unforced/failed cells have one field and Lazy_tag (246).
Callables use
an opaque constant rather than process-dependent code addresses.
"""
import math
import struct
from .caml_compare import _block, _immediate, _logical, _ExceptionSlot
from .caml_option import NONE, SomeBox
from .caml_polyvar import _PolyTag
from .caml_string import encode

_MASK = 0xffffffff


def _rot(value, count):
    return ((value << count) | (value >> (32 - count))) & _MASK


def _mix(h, d):
    d = _rot((d * 0xcc9e2d51) & _MASK, 15)
    h ^= (d * 0x1b873593) & _MASK
    return (_rot(h, 13) * 5 + 0xe6546b64) & _MASK


def _finish(h):
    h ^= h >> 16
    h = (h * 0x85ebca6b) & _MASK
    h ^= h >> 13
    h = (h * 0xc2b2ae35) & _MASK
    h ^= h >> 16
    return h & 0x3fffffff


def _string(h, raw):
    for i in range(0, len(raw), 4):
        h = _mix(h, int.from_bytes(raw[i:i + 4], "little"))
    return h ^ (len(raw) & _MASK)


def caml_string_hash(seed, s):
    return _finish(_string(seed & _MASK, encode(s)))


def caml_hash(count, limit, seed, obj):
    size = 256 if limit < 0 or limit > 256 else limit
    queue = [obj]
    read = 0
    h = seed & _MASK
    while read < len(queue) and count > 0:
        # Normalize raw exported constructor IDs before string dispatch.
        value = _logical(queue[read])
        read += 1
        if value is NONE or value is None or type(value) in (int, bool, _PolyTag):
            n = 0 if value is NONE else _immediate(value)
            # Native immediate representation, with 32/64 compatible folding.
            n = (n << 1) + 1
            h = _mix(h, n ^ (n >> 32) ^ (n >> 63))
            count -= 1
        elif isinstance(value, (str, bytes, bytearray)):
            raw = encode(value) if isinstance(value, str) else value
            h = _string(h, raw)
            count -= 1
        elif isinstance(value, float):
            bits = (0x7ff0000000000001 if math.isnan(value) else
                    struct.unpack("<Q", struct.pack("<d", 0.0 if value == 0.0 else value))[0])
            h = _mix(_mix(h, bits & _MASK), bits >> 32)
            count -= 1
        elif isinstance(value, _ExceptionSlot):
            n = value.ordinal  # Object_tag hashes the untagged Oid_val
            h = _mix(h, n ^ (n >> 32) ^ (n >> 63))
            count -= 1
        elif isinstance(value, BaseException):
            h = _mix(h, 9)  # opaque foreign exceptions may collide
            count -= 1
        elif callable(value):
            h = _mix(h, 247)
            count -= 1
        else:
            if type(value) is SomeBox:
                tag, fields = 0, (NONE if value.depth == 0 else SomeBox(value.depth - 1),)
            else:
                tag, fields = _block(value)
            h = _mix(h, (len(fields) << 10) | tag)
            # This is a bounded total queue, not a circular queue: read slots
            # are never reused. Cycles therefore terminate even without leaves.
            available = max(0, size - len(queue))
            for i in range(min(len(fields), available)):
                queue.append(fields[i])
    return _finish(h)
