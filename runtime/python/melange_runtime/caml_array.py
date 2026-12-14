# SPDX-License-Identifier: MIT
"""OCaml arrays represented by Python lists."""
from .caml_string import invalid
from . import caml_option

# Belt host-array holes are distinct from an explicitly stored option None.
# Ordinary OCaml array reads expose a hole as the projected undefined option.
UNINITIALIZED = object()


def _range(a, start, length, operation):
    if start < 0 or length < 0 or start > len(a) - length:
        invalid(operation)


def caml_array_make(n, value):
    if n < 0:
        invalid("Array.make")
    return [value] * n


def caml_array_create_float(n):
    if n < 0:
        invalid("Float.Array.create")
    return [0.0] * n


caml_floatarray_create = caml_array_create_float
caml_floatarray_make = caml_array_make


def caml_array_sub(a, start, length):
    _range(a, start, length, "Array.sub")
    return a[start:start + length]


def caml_array_append(a, b):
    return a + b


def caml_array_concat(arrays):
    result = []
    while arrays != 0:
        result.extend(arrays["hd"])
        arrays = arrays["tl"]
    return result


def caml_array_blit(src, src_pos, dst, dst_pos, length):
    _range(src, src_pos, length, "Array.blit")
    _range(dst, dst_pos, length, "Array.blit")
    dst[dst_pos:dst_pos + length] = src[src_pos:src_pos + length]


caml_floatarray_blit = caml_array_blit


def caml_array_fill(a, start, length, value):
    _range(a, start, length, "Array.fill")
    a[start:start + length] = [value] * length


def caml_array_get(a, i):
    if i < 0 or i >= len(a):
        invalid("index out of bounds")
    value = a[i]
    return caml_option.NONE if value is UNINITIALIZED else value


def caml_array_set(a, i, value):
    if i < 0 or i >= len(a):
        invalid("index out of bounds")
    a[i] = value


# Invalid unsafe indices have unspecified OCaml behavior. Use the checked
# helpers so Python negative indexing never turns an invalid index into data.
get_unchecked = caml_array_get
set_unchecked = caml_array_set


def length(a):
    return len(a)
