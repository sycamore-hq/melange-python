# SPDX-License-Identifier: MIT
"""OCaml 5.3 bytecode references; generator command in test_caml_format.py.

Coordinator decision (NAT-810): multiple NaNs propagate the first NaN operand
in argument order, matching the ocaml bytecode oracle. IEEE 754 leaves this
selection unspecified and ocamlopt can differ. Single-NaN signs, including
zero-times-infinity with a NaN addend, are checked exactly on both Pythons.
"""
import math
import pytest
from melange_runtime import caml_float
from test_caml_format import REFERENCES, argument, check

FLOAT_CASES = [c for c in REFERENCES if c["module"] == "float"]


@pytest.mark.parametrize("case", FLOAT_CASES, ids=lambda c: c["expression"])
def test_native_float(case):
    check(case, getattr(caml_float, case["function"]),
          [argument(a) for a in case["args"]])


@pytest.mark.parametrize("case", [c for c in FLOAT_CASES if c["function"] == "fma"])
def test_fma_python312_fallback(case):
    check(case, caml_float._fma_fallback, [argument(a) for a in case["args"]])


def test_tuple_results():
    assert caml_float.frexp(12.) == (0.75, 4)
    assert caml_float.modf(-1.25) == (-0.25, -1.)
    assert math.copysign(1., caml_float.modf(-0.)[0]) == -1.


def test_hex_delegate():
    assert caml_float.hexstring_of_float(-0., -1, 45) == "-0x0p+0"
