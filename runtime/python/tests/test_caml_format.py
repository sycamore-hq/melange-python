# SPDX-License-Identifier: MIT
"""Native OCaml 5.3 numeric references.

Regenerate with:
TMPDIR="$HOME/.cache/opam-tmp" python3 runtime/python/tests/generate_numeric_references.py
The generator runs: opam exec -- ocaml -noinit <temporary-reference.ml>
Int32 supplies the native reference for target int/nativeint (ADR 0002).
Native float parsing accepts leading ASCII whitespace and freely removes
underscores. These observed rules take precedence over a stricter grammar.
"""
import json
import math
from pathlib import Path
import struct

import pytest
from melange_runtime import caml_format
from melange_runtime.caml_exceptions import CamlError

REFERENCES = json.loads(Path(__file__).with_name("numeric_references.json").read_text())


def argument(value):
    if not isinstance(value, str):
        return value
    specials = {"infinity": math.inf, "neg_infinity": -math.inf,
                "nan": math.nan, "-.nan": -math.nan,
                "qnan": math.nan, "-.qnan": -math.nan}
    if value in specials:
        return specials[value]
    return float.fromhex(value) if "0x" in value.lower() else float(value)


def check(case, function, args):
    expected = case["expected"]
    if expected.startswith("Failure:"):
        with pytest.raises(CamlError) as error:
            function(*args)
        assert error.value.value["MEL_EXN_ID"] == "Failure"
        assert error.value.value["_1"] == expected.removeprefix("Failure:")
        return
    actual = function(*args)
    if case["kind"] == "float":
        reference = struct.unpack(">d", bytes.fromhex(expected))[0]
        if math.isnan(reference):
            assert math.isnan(actual)
            assert math.copysign(1., actual) == math.copysign(1., reference)
            if case["function"] == "float_of_string":
                assert struct.pack(">d", actual).hex() == expected
        else:
            assert struct.pack(">d", actual).hex() == expected
    elif case["kind"] == "int":
        assert actual == int(expected)
    elif case["kind"] == "bool":
        assert actual is (expected == "true")
    else:
        assert actual == expected


FORMAT_CASES = [c for c in REFERENCES if c["module"] == "format"]


@pytest.mark.parametrize("case", FORMAT_CASES, ids=lambda c: c["expression"])
def test_native_format(case):
    args = list(case["args"])
    if case["function"] == "format_float":
        args[1] = argument(args[1])
    elif case["function"].startswith("hexstring_of_float"):
        args[0] = argument(args[0])
    if case["function"] == "hexstring_of_float_upper":
        # The caller (CamlinternalFormat), rather than the primitive, applies
        # uppercase for %H in the native protocol.
        check(case, lambda *a: caml_format.hexstring_of_float(*a).upper(), args)
    else:
        check(case, getattr(caml_format, case["function"]), args)


@pytest.mark.parametrize("function", [
    caml_format.int_of_string, caml_format.int32_of_string,
    caml_format.int64_of_string, caml_format.float_of_string])
@pytest.mark.parametrize("text", ["é", "\udcff", "１２", "1\x00"])
def test_non_ascii_and_raw_bytes(function, text):
    with pytest.raises(CamlError):
        function(text)


@pytest.mark.parametrize("pattern", ["%nf", "%lf", "%Lf", "%llf", "%hf"])
def test_float_rejects_integer_length_modifiers(pattern):
    with pytest.raises(CamlError) as error:
        caml_format.format_float(pattern, 1.)
    assert error.value.value["MEL_EXN_ID"] == "Invalid_argument"
