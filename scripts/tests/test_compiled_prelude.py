# SPDX-License-Identifier: MIT
"""The published prelude runs standalone and retains lazy alias imports."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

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


def test_golden_harness_preserves_prelude_call_metadata(tmp_path):
    import ast
    import importlib.util

    subprocess.run(['dune', 'build', '@stdlib-py/prelude', 'lib/py/Py.py'],
                   cwd=ROOT, check=True)
    spec = importlib.util.spec_from_file_location('golden_runner', ROOT / 'tests/golden/run_case.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    case = tmp_path / 'case'
    case.mkdir()
    (case / 'main.ml').write_text(
        'let f a b = Pair.map_fst a b\n'
        'let () = print_int (fst (f succ (1, 2))); print_newline ()\n')
    (case / 'expected.stdout').write_text('2\n')
    output = tmp_path / 'output'
    output.mkdir()
    subprocess.run([sys.executable, str(ROOT / 'scripts/install-python-runtime.py'),
                    str(ROOT / 'runtime/python/melange_runtime'), str(output)], check=True)
    build = ROOT / '_build/default'
    assert runner.run_case(case, build / 'compiler/bin/melpy_main.exe',
                           os.pathsep.join(str(build / p) for p in ('lib/py', 'stdlib-py/dist')),
                           output)
    calls = [n for n in ast.walk(ast.parse((output / 'main.py').read_text()))
             if isinstance(n, ast.Call)]
    assert any(isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
               and n.func.value.id == 'Pair' and n.func.attr == 'map_fst' for n in calls)
    assert not any(isinstance(n.func, ast.Attribute) and n.func.attr == '_2'
                   and n.args and isinstance(n.args[0], ast.Attribute)
                   and n.args[0].attr == 'map_fst' for n in calls)


def test_compiled_lazy_shared_thunk_and_exception_graph_gc():
    subprocess.run(['dune', 'build', '@stdlib-py/prelude'], cwd=ROOT, check=True)
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c', '''
import gc
import weakref
import Lazy
from melange_runtime import caml_lazy, caml_compare
class Capture:
    pass
error = ValueError("foreign")
def make():
    capture = Capture()
    def thunk(_unit):
        local = capture
        try:
            raise KeyError("context")
        except KeyError as context:
            raise error from context
    x, y = Lazy.from_fun(thunk), Lazy.from_fun(thunk)
    assert x is not y
    assert x["VAL"] is y["VAL"] is thunk
    assert caml_compare.caml_compare(x, y) == 0
    return x, weakref.ref(thunk), weakref.ref(capture)
value, thunk_ref, capture_ref = make()
depths = []
for i in range(10001):
    try:
        caml_lazy.caml_lazy_force(value)
    except ValueError as caught:
        assert caught is error
        if i in (10, 10000):
            depth, tb = 0, caught.__traceback__
            while tb is not None:
                depth += 1
                tb = tb.tb_next
            depths.append(depth)
gc.collect()
assert thunk_ref() is None
assert capture_ref() is None
assert depths[0] == depths[1] <= 4
'''], cwd=ROOT / '_build/default/stdlib-py/dist', env=env, check=True)

@pytest.mark.parametrize("explicit, pending, status, output, diagnostic", [
    (False, 'print_endline "older"', 1, b"older\n", True),
    (True, 'print_endline "older"', 1, b"older\n", True),
    (False, 'print_endline "older"; exit 9', 9, b"older\n", False),
    (True, 'print_endline "older"; exit 9', 9, b"older\n", False),
    (False, 'ignore ([%py.raw "__import__(\'sys\').exit(11)"] : int)', 11, b"", False),
    (True, 'ignore ([%py.raw "__import__(\'sys\').exit(11)"] : int)', 11, b"", False),
    (False, 'ignore ([%py.raw "int(\'secondary\')"] : int)', 1, b"", True),
    (True, 'ignore ([%py.raw "int(\'secondary\')"] : int)', 1, b"", True),
])
def test_raw_shutdown_failure_retries_callbacks_and_preserves_status(
        tmp_path, explicit, pending, status, output, diagnostic):
    import shutil
    subprocess.run(['dune', 'build', '@stdlib-py/prelude', 'compiler/bin/melppx.exe'], cwd=ROOT, check=True)
    source = (
        'let () = at_exit (fun () -> ' + pending + '); '
        'at_exit (fun () -> ignore ([%py.raw "int(\'bad\')"] : int))'
        + ('; exit 0' if explicit else '') + '\n')
    (tmp_path / 'main.ml').write_text(source)
    build = ROOT / '_build/default'
    env = dict(os.environ, MELANGELIB=str(build / 'stdlib-py/dist'))
    env.pop('PYTHONPATH', None)
    subprocess.run([str(build / 'compiler/bin/melpy_main.exe'), '--target', 'python',
                    '-ppx', str(build / 'compiler/bin/melppx.exe'), '-o', 'Main.py', 'main.ml'],
                   cwd=tmp_path, env=env, check=True)
    for path in (build / 'stdlib-py/dist').glob('*.py'):
        shutil.copyfile(path, tmp_path / path.name)
    subprocess.run([sys.executable, str(ROOT / 'scripts/install-python-runtime.py'),
                    str(ROOT / 'runtime/python/melange_runtime'), str(tmp_path)], check=True)
    result = subprocess.run([sys.executable, 'Main.py'], cwd=tmp_path, env=env,
                            capture_output=True)
    assert result.returncode == status, result.stderr
    assert result.stdout == output
    assert b"Exception ignored in atexit" not in result.stderr
    if diagnostic:
        assert b"ValueError: invalid literal for int() with base 10: 'bad'" in result.stderr
        assert b"ValueError: invalid literal for int() with base 10: 'secondary'" not in result.stderr
    else:
        assert result.stderr == b""

    if explicit:
        embedded = subprocess.run(
            [sys.executable, '-c',
             'import atexit, runpy; atexit.register(print, "host cleanup"); '
             'runpy.run_path("Main.py", run_name="__main__")'],
            cwd=tmp_path, env=env, capture_output=True)
        assert embedded.returncode == status, embedded.stderr
        assert embedded.stdout == output + b"host cleanup\n"
        if diagnostic:
            assert b"ValueError: invalid literal for int() with base 10: 'bad'" in embedded.stderr
            assert b"ValueError: invalid literal for int() with base 10: 'secondary'" not in embedded.stderr
        else:
            assert embedded.stderr == b""


@pytest.mark.parametrize("source, expected_output, diagnostic, status", [
    ('import Stdlib, code; code.InteractiveConsole().push("1/0"); print("still running")',
     b"still running\n", b"ZeroDivisionError", 0),
    ('import Stdlib, atexit; atexit.register(print, "host cleanup"); int("bad")',
     b"host cleanup\n", b"ValueError", 1),
    ('import atexit; atexit.register(print, "host cleanup"); import Stdlib; int("bad")',
     b"host cleanup\n", b"ValueError", 1),
    ('import atexit; atexit.register(print, "host cleanup"); import Stdlib',
     b"host cleanup\n", b"", 0),
    ('import Stdlib, atexit; atexit.register(print, "host cleanup")',
     b"host cleanup\n", b"", 0),
    ('import Stdlib; raise KeyboardInterrupt',
     b"", b"KeyboardInterrupt", "sigint"),
    ('import sys, atexit; hook = lambda *args: print("host reporter"); '
     'sys.excepthook = hook; atexit.register(print, "host cleanup"); '
     'import Stdlib; assert sys.excepthook is hook; int("bad")',
     b"host reporter\nhost cleanup\n", b"", 1),
])
def test_imported_prelude_preserves_host_python_lifecycle(
        source, expected_output, diagnostic, status):
    import signal
    subprocess.run(['dune', 'build', '@stdlib-py/prelude'], cwd=ROOT, check=True)
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    dist = ROOT / '_build/default/stdlib-py/dist'
    if status == "sigint":
        baseline = subprocess.run([sys.executable, '-c', 'raise KeyboardInterrupt'],
                                  env=env, capture_output=True)
        assert baseline.returncode == -signal.SIGINT
        status = baseline.returncode
    result = subprocess.run([sys.executable, '-c', source], cwd=dist, env=env,
                            capture_output=True)
    assert result.returncode == status, result.stderr
    assert result.stdout == expected_output
    if diagnostic:
        assert diagnostic in result.stderr
    else:
        assert result.stderr == b""
    assert b"Fatal error:" not in result.stderr
    assert b"Exception ignored in atexit" not in result.stderr


@pytest.mark.parametrize("failure_kind", ["raw", "ocaml", "interrupt"])
def test_compiled_main_fatal_boundary_runs_host_cleanup(tmp_path, failure_kind):
    import shutil
    import signal
    subprocess.run(['dune', 'build', '@stdlib-py/prelude', 'compiler/bin/melppx.exe'],
                   cwd=ROOT, check=True)
    build = ROOT / '_build/default'
    failure = {
        "ocaml": 'failwith "boom"',
        "raw": """ignore ([%py.raw "int('bad')"] : int)""",
        "interrupt": """ignore ([%py.raw "(_ for _ in ()).throw(KeyboardInterrupt())"] : int)""",
    }[failure_kind]
    (tmp_path / 'main.ml').write_text(
        'let () = at_exit (fun () -> print_endline "older"); ' + failure + '\n')
    env = dict(os.environ, MELANGELIB=str(build / 'stdlib-py/dist'))
    env.pop('PYTHONPATH', None)
    subprocess.run([str(build / 'compiler/bin/melpy_main.exe'), '--target', 'python',
                    '-ppx', str(build / 'compiler/bin/melppx.exe'),
                    '-o', 'Main.py', 'main.ml'], cwd=tmp_path, env=env, check=True)
    for path in (build / 'stdlib-py/dist').glob('*.py'):
        shutil.copyfile(path, tmp_path / path.name)
    subprocess.run([sys.executable, str(ROOT / 'scripts/install-python-runtime.py'),
                    str(ROOT / 'runtime/python/melange_runtime'), str(tmp_path)], check=True)
    result = subprocess.run([sys.executable, '-c',
        'import atexit, runpy; atexit.register(print, "host cleanup"); '
        'runpy.run_path("Main.py", run_name="__main__")'],
        cwd=tmp_path, env=env, capture_output=True)
    expected_status = {"ocaml": 2, "raw": 1, "interrupt": -signal.SIGINT}[failure_kind]
    assert result.returncode == expected_status, result.stderr
    assert result.stdout == b"older\nhost cleanup\n"
    if failure_kind == "ocaml":
        assert result.stderr == b'Fatal error: exception Failure("boom")\n'
    elif failure_kind == "interrupt":
        assert b"KeyboardInterrupt" in result.stderr
        assert b"Fatal error:" not in result.stderr
    else:
        assert b"ValueError: invalid literal for int() with base 10: 'bad'" in result.stderr
        assert b"Exception ignored" not in result.stderr
        imported = subprocess.run([sys.executable, '-c', '''
import sys
original = sys.excepthook
try:
    import Main
except ValueError:
    print("caught", flush=True)
assert sys.excepthook is original
print("running", flush=True)
'''], cwd=tmp_path, env=env, capture_output=True)
        assert imported.returncode == 0, imported.stderr
        assert imported.stdout == b"caught\nrunning\nolder\n"
        assert imported.stderr == b""
