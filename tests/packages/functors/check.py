# SPDX-License-Identifier: MIT
"""Compare separately compiled functors with native OCaml stdout."""
import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys

os.environ["MELANGELIB"] = os.pathsep.join(
    str(Path(p).resolve()) for p in os.environ["MELANGELIB"].split(os.pathsep))
os.environ["PYTHONPATH"] = str(Path(os.environ["PYTHONPATH"]).resolve())
compiler = str(Path(sys.argv[1]).resolve())
units = ("external_arg", "functor_unit", "lib", "main")


def run(*args):
    return subprocess.check_output(args)


for unit in units:
    run(compiler, "--target", "python", "-I", ".", "-o",
        unit.capitalize() + ".py", unit + ".ml")
    ast.parse(Path(unit.capitalize() + ".py").read_text())
output = run(sys.executable, "Main.py")
assert output == Path("expected.stdout").read_bytes(), output

# Inspect the runtime representation and signature hiding, not generated text.
probe = """
from types import SimpleNamespace, ModuleType
import External_arg, Functor_unit, Lib
from melange_runtime import caml_module
assert isinstance(External_arg, ModuleType)
assert isinstance(Lib.Inst, SimpleNamespace)
assert Lib.Inst is not Lib.Again
assert set(Lib.Inst.__melange_export_names) == {"total", "next", "Sub"}
for name in ("private_helper", "counter"):
    try:
        caml_module.get(Lib.Inst, name)
    except AttributeError:
        pass
    else:
        raise AssertionError(name)
for module in (External_arg, Lib.Named, Lib.Named_again):
    for name, expected in (("def", 72), ("def_", 71), ("x'", 73),
                           ("x_prime", 74), ("__dict__", 75),
                           ("__class__", 76), ("source__dict__", 77)):
        assert caml_module.get(module, name) == expected, (module, name)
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
print("functors: Python stdout matches native OCaml " + version + " byte-for-byte")
print("functors: SimpleNamespace results, signature hiding and export-name lookup passed")
