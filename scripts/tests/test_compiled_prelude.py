# SPDX-License-Identifier: MIT
"""The published prelude runs standalone and retains lazy alias imports."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def test_compiled_prelude_without_pythonpath():
    subprocess.run(['dune', 'build', '@stdlib-py/prelude'], cwd=ROOT, check=True)
    dist = ROOT / '_build/default/stdlib-py/dist'
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', '''
import sys
import Stdlib
assert not any(name in sys.modules for name in ("List", "Array", "Buffer", "Float"))
import Atomic, Bool, Char, Uchar, Int, Int32, Int64, Float, Option, Result
import Either, Unit, Pair, Seq, Lazy, Printexc, Fun, Sys, Std_exit
from melange_runtime import caml_lazy, caml_exceptions
assert Pair.map_fst(lambda x: x + 1, (1, 2)) == (2, 2)
assert Bool.to_string(True) == "true"
assert Char.uppercase_ascii(97) == 65
assert Uchar.to_int(Uchar.of_int(65)) == 65
assert Int.compare(1, 2) == -1
assert Int32.to_string(42) == "42"
assert Int64.to_string(42) == "42"
assert Float.is_nan(Float.nan)
assert Unit.equal(None, None)
cell = Lazy.from_fun(lambda _: 42)
assert not Lazy.is_val(cell)
assert caml_lazy.caml_lazy_force(cell) == 42
assert Lazy.is_val(cell)
assert Printexc.to_string(caml_exceptions.Not_found) == "Not_found"
assert Fun.protect(lambda _: None, lambda _: 42) == 42
'''], cwd=dist, env=env, check=True)


def test_temporary_shims_are_removed():
    runtime = ROOT / 'runtime/python/melange_runtime'
    assert not (runtime / 'shim').exists()
    assert not (runtime / 'stdio.py').exists()
    assert not (ROOT / 'compiler/jscomp/core/py_js_ffi_shim.ml').exists()
    for path in (ROOT / '_build/default/stdlib-py/dist').glob('*.py'):
        text = path.read_text()
        assert 'melange_runtime.shim' not in text
        assert 'caml_m2_' not in text
