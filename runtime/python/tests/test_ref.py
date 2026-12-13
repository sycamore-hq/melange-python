# SPDX-License-Identifier: MIT
from melange_runtime import caml_ref


def test_reference_identity_and_descriptor():
    first = caml_ref.make(3)
    alias = first
    other = caml_ref.make(3)
    alias["contents"] = 4
    assert first["contents"] == 4
    assert other["contents"] == 3
    assert first.ocaml_tag == 0
    assert first.ocaml_fields == ("contents",)
    assert first.ocaml_kind == "fields"
