# SPDX-License-Identifier: MIT
"""Exercise real separately compiled units and compare with native OCaml."""
import ast
import os
import shutil
from pathlib import Path
import subprocess
import sys

os.environ["MELANGELIB"] = os.pathsep.join(str(Path(p).resolve()) for p in os.environ["MELANGELIB"].split(os.pathsep))
os.environ["PYTHONPATH"] = str(Path(os.environ["PYTHONPATH"]).resolve())

compiler = str(Path(sys.argv[1]).resolve())

def run(*args):
    return subprocess.check_output(args, text=True)

for unit in ('b', 'a'):
    run(compiler, '--target', 'python', '-I', '.', '-o', unit.upper() + '.py', unit + '.ml')
source = Path('A.py').read_text()
imports = [alias.name for node in ast.walk(ast.parse(source))
           if isinstance(node, ast.Import) for alias in node.names]
assert imports.count('B') == 1, source
assert 'B.f' in source and 'B.x' in source, source
output = run(sys.executable, 'A.py')
assert output == Path('expected.stdout').read_text(), output
# The compiler's .cmi format differs from native OCaml: isolate native artifacts.
Path('native').mkdir(exist_ok=True)
for unit in ('b', 'a'):
    shutil.copyfile(unit + '.ml', 'native/' + unit + '.ml')
os.chdir('native')
for unit in ('b', 'a'):
    run('ocamlc', '-c', unit + '.ml')
run('ocamlc', '-o', 'program', 'b.cmo', 'a.cmo')
native = run('./program')
assert native == output, (native, output)
print('two_modules: Python output matches native OCaml ' + run('ocamlc', '-version').strip())

os.chdir('..')
# Reversed source references must still produce sorted, deduplicated imports.
# Unit names can shadow Python keywords, builtins, or source constructors.
for name in ('C', 'D', 'None', 'True', 'False', 'Exception'):
    Path(name.lower() + '.ml').write_text('let x = Sys.opaque_identity 3\n')
    run(compiler, '--target', 'python', '-o', name + '.py', name.lower() + '.ml')
Path('edge.ml').write_text("""exception B
let () =
  print_int (D.x + C.x + B.x + None.x + True.x + False.x + Exception.x);
  print_newline ();
  try raise B with B -> print_endline "caught"
""")
run(compiler, '--target', 'python', '-I', '.', '-o', 'Edge.py', 'edge.ml')
source = Path('Edge.py').read_text()
imports = [alias.name for node in ast.walk(ast.parse(source))
           if isinstance(node, ast.Import) for alias in node.names]
# Keyword paths become __import__ calls in the scope pass.
assert imports == ['builtins', 'B', 'C', 'D', 'Exception'], source
assert 'import B as _mel_unit_B' in source, source
assert 'import Exception as _mel_unit_Exception' in source, source
assert run(sys.executable, 'Edge.py') == 'B initialized\n58\ncaught\n'
print('unit keyword, builtin, constructor collisions and sorted imports passed')
