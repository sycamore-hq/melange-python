# Copyright (C) 2026 Nathan Sculli. MIT.
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "upstream_js", Path(__file__).resolve().parents[1] / "run-upstream-js.py"
)
upstream_js = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upstream_js)


@pytest.mark.parametrize("entry", [
    "old.t | removed upstream case", "good.t | ", "good.t", "../good.t | path",
    "good.t | reason\ngood.t | duplicate",
    "sys-argv.t ||", "sys-argv.t | reason | extra", " | reason", "   | reason",
    "sys-argv.t |   ",
])
def test_invalid_exclusions_fail_closed(tmp_path, entry):
    manifest = tmp_path / "exclusions.txt"
    manifest.write_text(entry)
    with pytest.raises(ValueError):
        upstream_js.load_exclusions(manifest, {"good.t", "sys-argv.t"})


def test_documented_case_is_selected_for_exclusion(tmp_path):
    manifest = tmp_path / "exclusions.txt"
    manifest.write_text("# toolchain pin\n\ngood.t | unsupported syntax\n")
    assert upstream_js.load_exclusions(manifest, {"good.t", "other.t"}) == {
        "good.t": "unsupported syntax"
    }
