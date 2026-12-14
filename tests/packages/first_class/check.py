# SPDX-License-Identifier: MIT
"""Compare local and first-class modules with native OCaml stdout."""
import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys

os.environ["MELANGELIB"] = os.pathsep.join(
    str(Path(p).resolve()) for p in os.environ["MELANGELIB"].split(os.pathsep))
os.environ.pop("PYTHONPATH", None)
compiler = str(Path(sys.argv[1]).resolve())
units = ("external_unit", "main")


stdlib = Path(os.environ["MELANGELIB"].split(os.pathsep)[0])


def run(*args):
    for module in stdlib.glob("*.py"):
        if not Path(module.name).exists():
            shutil.copyfile(module, module.name)
    metadata = Path(".melange-python-cmj")
    metadata.mkdir(exist_ok=True)
    for cmj in (stdlib / ".melange-python-cmj").glob("*.cmj"):
        shutil.copyfile(cmj, metadata / cmj.name)
    return subprocess.check_output(args)


for unit in units:
    run(compiler, "--target", "python", "-I", ".", "-o",
        unit.capitalize() + ".py", unit + ".ml")
    ast.parse(Path(unit.capitalize() + ".py").read_text())
output = run(sys.executable, "Main.py")
assert output == Path("expected.stdout").read_bytes(), output

probe = """
from types import ModuleType, SimpleNamespace
from contextlib import redirect_stdout
from io import StringIO
from melange_runtime import caml_module
with redirect_stdout(StringIO()):
    import Main, External_unit
assert isinstance(Main.exact, ModuleType)
assert Main.exact is External_unit
for packed in (Main.narrow, Main.names, Main.via_functor, Main.anonymous, Main.local(3)):
    assert isinstance(packed, SimpleNamespace)
assert set(Main.narrow.__melange_export_names) == {"value", "add"}
assert set(Main.names.__melange_export_names) == {"__dict__", "x'", "def", "x_prime"}
for module in (Main.names, External_unit):
    for name, value in (("__dict__", 7), ("x'", 6), ("def", 5), ("x_prime", 4)):
        assert caml_module.get(module, name) == value
try:
    caml_module.get(Main.narrow, "hidden")
except AttributeError:
    pass
else:
    raise AssertionError("packed signature exposed hidden field")
"""
run(sys.executable, "-c", probe)

Path("native").mkdir(exist_ok=True)
for unit in units:
    shutil.copyfile(unit + ".ml", "native/" + unit + ".ml")
os.chdir("native")
version = run("ocamlc", "-version").decode().strip()
assert version == "5.3.0", version
for unit in units:
    run("ocamlc", "-c", unit + ".ml")
run("ocamlc", "-o", "program", *(unit + ".cmo" for unit in units))
native = run("./program")
assert native == output, (native, output)
print("first_class: Python stdout matches native OCaml " + version + " byte-for-byte")
