# SPDX-License-Identifier: MIT
"""Exercise real separately compiled units and compare with native OCaml."""
import ast
import os
import shutil
from pathlib import Path
import subprocess
import sys

os.environ["MELANGELIB"] = os.pathsep.join(str(Path(p).resolve()) for p in os.environ["MELANGELIB"].split(os.pathsep))
os.environ.pop("PYTHONPATH", None)
runtime = Path("melange_runtime").resolve()
installer = Path("../../../scripts/install-python-runtime.py").resolve()

compiler = str(Path(sys.argv[1]).resolve())

stdlib = Path(os.environ["MELANGELIB"].split(os.pathsep)[0])


def run(*args):
    for module in stdlib.glob("*.py"):
        if not Path(module.name).exists():
            shutil.copyfile(module, module.name)
    metadata = Path(".melange-python-cmj")
    metadata.mkdir(exist_ok=True)
    for cmj in (stdlib / ".melange-python-cmj").glob("*.cmj"):
        shutil.copyfile(cmj, metadata / cmj.name)
    return subprocess.check_output(args, text=True)

for unit in ('b', 'a'):
    run(compiler, '--target', 'python', '-I', '.', unit + '.ml')
source = Path('A.py').read_text()
imports = [alias.name for node in ast.walk(ast.parse(source))
           if isinstance(node, ast.Import) for alias in node.names]
assert imports.count('B') == 1, source
assert 'B.f' in source and 'B.x' in source, source
output = subprocess.check_output([sys.executable, 'A.py'])
assert output == Path('expected.stdout').read_bytes(), output
# Run from a clean parent with a local runtime and no PYTHONPATH.
Path('package_parent').mkdir()
run(sys.executable, '../../../scripts/init-python-package.py', 'package_parent/pkg')
for unit in ('b', 'a'):
    shutil.copyfile(unit + '.ml', 'package_parent/pkg/' + unit + '.ml')
    run(compiler, '--target', 'python', '-I', 'package_parent/pkg',
        'package_parent/pkg/' + unit + '.ml')
for module in stdlib.glob('*.py'):
    shutil.copyfile(module, Path('package_parent/pkg') / module.name)
package_parent = Path('package_parent').resolve()
assert (package_parent / 'pkg/__init__.py').is_file()
assert (package_parent / 'pkg/A.py').is_file() and (package_parent / 'pkg/B.py').is_file()
run(sys.executable, str(installer), str(runtime), str(package_parent))
package_env = dict(os.environ)
probe = ('import sys; import pkg.A, pkg.B; '
         'assert pkg.A.B is pkg.B; assert "B" not in sys.modules')
assert subprocess.check_output([sys.executable, '-c', probe],
                               cwd=package_parent, env=package_env) == output
assert subprocess.check_output([sys.executable, '-m', 'pkg.A'],
                               cwd=package_parent, env=package_env) == output
# Preserve custom initialization, but load the sibling module rather than its
# namesake package attribute. Each fresh interpreter must initialize B once.
marker = package_parent / 'pkg/__init__.py'
marker.write_text('B = None\n')
run(sys.executable, '../../../scripts/init-python-package.py', str(marker.parent))
assert marker.read_text() == 'B = None\n'
probe = ('import sys; import pkg.A; '
         'assert pkg.A.B is sys.modules["pkg.B"]; '
         'import pkg.B; assert pkg.A.B is pkg.B; '
         'assert "B" not in sys.modules')
assert subprocess.check_output([sys.executable, '-c', probe],
                               cwd=package_parent, env=package_env) == output
assert subprocess.check_output([sys.executable, '-m', 'pkg.A'],
                               cwd=package_parent, env=package_env) == output
# Flat script and module execution continue to resolve top-level siblings.
assert subprocess.check_output([sys.executable, '-m', 'A']) == output
assert subprocess.check_output([sys.executable, '-m', 'Main'], cwd='dist') == output

# The compiler's .cmi format differs from native OCaml: isolate native artifacts.
Path('native').mkdir(exist_ok=True)
for unit in ('b', 'a'):
    shutil.copyfile(unit + '.ml', 'native/' + unit + '.ml')
os.chdir('native')
for unit in ('b', 'a'):
    run('ocamlc', '-c', unit + '.ml')
run('ocamlc', '-o', 'program', 'b.cmo', 'a.cmo')
native = subprocess.check_output(['./program'])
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
# Keyword paths use importlib rather than syntactically invalid imports.
assert imports == ['B', 'C', 'D', 'Exception', 'Stdlib'], source
assert 'import B as _mel_unit_B' in source, source
assert 'import Exception as _mel_unit_Exception' in source, source
assert run(sys.executable, 'Edge.py') == 'B initialized\n58\ncaught\n'
# Reserved/builtin unit aliases and keyword modules also resolve within packages.
for name in ('Edge', 'B', 'C', 'D', 'None', 'True', 'False', 'Exception'):
    shutil.copyfile(name + '.py', package_parent / ('pkg/' + name + '.py'))
probe = ('import importlib, sys; import pkg.Edge, pkg.B; '
         'assert pkg.Edge._mel_unit_B is pkg.B; '
         'assert pkg.Edge._mel_unit_Exception is importlib.import_module("pkg.Exception"); '
         'assert "B" not in sys.modules')
assert subprocess.check_output([sys.executable, '-c', probe],
    cwd=package_parent, env=package_env) == b'B initialized\n58\ncaught\n'

print('unit keyword, builtin, constructor collisions and sorted imports passed')


def regression(name, sources, expected, interfaces=None, entry="a"):
    """Build Python and native in separate directories, compare stdout bytes."""
    Path(name).mkdir()
    run(sys.executable, str(installer), str(runtime), name)
    os.chdir(name)
    for filename, source in (interfaces or {}).items():
        Path(filename + '.mli').write_text(source)
        run(compiler, '--target', 'python', '-I', '.', '-c',
            '-o', filename.capitalize() + '.cmi', filename + '.mli')
    for filename, source in sources.items():
        Path(filename + '.ml').write_text(source)
        run(compiler, '--target', 'python', '-I', '.', '-o',
            filename.capitalize() + '.py', filename + '.ml')
        ast.parse(Path(filename.capitalize() + '.py').read_text())
    output = subprocess.check_output([sys.executable, entry.capitalize() + '.py'])
    assert output == expected, (name, output)
    Path('native').mkdir()
    for filename in sources:
        shutil.copyfile(filename + '.ml', 'native/' + filename + '.ml')
    for filename in (interfaces or {}):
        shutil.copyfile(filename + '.mli', 'native/' + filename + '.mli')
    os.chdir('native')
    for filename in (interfaces or {}):
        run('ocamlc', '-c', filename + '.mli')
    for filename in sources:
        run('ocamlc', '-c', filename + '.ml')
    run('ocamlc', '-o', 'program', *(f + '.cmo' for f in sources))
    native = subprocess.check_output(['./program'])
    assert native == output, (name, native, output)
    os.chdir('..')
    source = Path(entry.capitalize() + '.py').read_text()
    os.chdir('..')
    print(name + ': Python stdout matches native OCaml 5.3.0 byte-for-byte')
    return source


source = regression('apostrophe', {
    "b'": 'let x = 24\n',
    "b''": 'let x = 2\n',
    'b_prime': 'let x = 1\n',
    'a': "let _mel_import_module = 99\nlet () = print_int B'.x; ignore B_prime.x; ignore B''.x\n",
}, b'24')
assert source.count('from importlib import import_module as _mel_import_module') == 1
assert source.count('_mel_import_module("B\'")') == 1
assert 'import B_prime' in source
for name in ("B'", "B''", 'B_prime', 'A'):
    shutil.copyfile('apostrophe/' + name + '.py', package_parent / ('pkg/' + name + '.py'))
probe = ('import importlib; import pkg.A; '
         'assert pkg.A._mel_unit_encoded_4227 is importlib.import_module(' + repr("pkg.B'") + ')')
assert subprocess.check_output([sys.executable, '-c', probe],
    cwd=package_parent, env=package_env) == b'24'


source = regression('alias_initialization', {
    'b': 'let () = print_endline "B"\n',
    'a': 'module M = B\nlet () = print_endline "A"\n',
}, b'B\nA\n')
assert sum(alias.name == 'B' for node in ast.walk(ast.parse(source))
           if isinstance(node, ast.Import) for alias in node.names) == 1, source

regression('nested_alias', {
    'b': 'let x = 42\n',
    'c': 'module M : sig val x : int end = B\n',
    'a': 'let () = print_int C.M.x\n',
}, b'42')

# Restricted and reordered signatures exercise both direct module objects and
# materialized module blocks; raw-name lookup must use the actual exporter map.
regression('nested_collision', {
    'b': "let x' = 1\nlet x_prime = 42\nlet y = 24\n",
    'c': 'module M : sig val x_prime : int end = B\n'
         'module Reordered : sig val y : int val x_prime : int end = B\n',
    'a': 'module Saved = C.M\n'
         'let () = let module N = C.M in print_int N.x_prime; print_newline (); '
         'print_int C.Reordered.y; print_newline (); print_int C.Reordered.x_prime\n',
}, b'42\n24\n42')

# Data-model descriptors must never intercept exported OCaml bindings, on
# either compilation-unit objects or materialized SimpleNamespace modules.
regression('dunder_exports', {
    'b': 'let __dict__ = 42\nlet __class__ = 43\nlet __name__ = "x"\n'
         'let __getattr__ = 44\nlet __all__ = 45\nlet __dict___ = 46\n'
         'let source__dict__ = 47\n',
    'c': 'module M = struct let __dict__ = 48 let __class__ = 49 '
         'let __name__ = "nested" let __repr__ = 50 end\n',
    'a': 'let () = print_int B.__dict__; print_newline (); '
         'print_int B.__class__; print_newline (); print_endline B.__name__; '
         'print_int B.__getattr__; print_newline (); '
         'print_int B.__all__; print_newline (); '
         'print_int B.__dict___; print_newline (); '
         'print_int B.source__dict__; print_newline (); '
         'print_int C.M.__dict__; print_newline (); '
         'print_int C.M.__class__; print_newline (); '
         'print_endline C.M.__name__; print_int C.M.__repr__\n',
}, b'42\n43\nx\n44\n45\n46\n47\n48\n49\nnested\n50')

# Defining an OCaml __name__ must preserve Python's entry-point identity, both
# when run as __main__ and imported; also exercise the uncaught-error handler.
Path('main_dunder').mkdir()
run(sys.executable, str(installer), str(runtime), 'main_dunder')
os.chdir('main_dunder')
Path('entry.ml').write_text('let __name__ = "x"\nlet () = failwith "dunder entry"\n')
run(compiler, '--target', 'python', '-I', '.', '-o', 'Entry.py', 'entry.ml')
source = Path('Entry.py').read_text()
assert 'source__name__ = "x"' in source, source
probe = ('import runpy\ntry:\n'
         '    runpy.run_path("Entry.py", run_name="__main__")\n'
         'except SystemExit as ex:\n    assert ex.code == 2\n'
         'else:\n    raise AssertionError("entry-point handler did not run")\n')
result = subprocess.run([sys.executable, '-c', probe], capture_output=True)
assert result.returncode == 0, result.stderr
assert b'Fatal error: exception Failure("dunder entry")' in result.stderr, result.stderr
probe = ('from melange_runtime.caml_exceptions import CamlError\n'
         'try:\n    import Entry\nexcept CamlError:\n    pass\n'
         'else:\n    raise AssertionError("import did not propagate CamlError")\n')
run(sys.executable, '-c', probe)
os.chdir('..')
print('OCaml __name__ preserves Python entry-point and imported-module exception behavior')


regression('stdlib_interface_alias', {
    'b': 'module M = Stdlib\n',
    'a': 'let () = B.M.print_int 42; B.M.print_newline (); '
         'B.M.print_endline (B.M.(^) "alias:" (B.M.string_of_int 24)); '
         'B.M.print_endline (B.M.string_of_bool (B.M.not false)); '
         '(match B.M.(@) [1] [2] with [a; b] -> B.M.print_int (a + b) | _ -> assert false); '
         'B.M.print_newline (); '
         '(try raise B.M.Exit with B.M.Exit -> B.M.print_endline "exit"); '
         '(try B.M.failwith "message" with B.M.Failure s -> B.M.print_endline s)\n',
}, b'42\nalias:24\ntrue\n3\nexit\nmessage\n',
    interfaces={'b': 'module M : module type of Stdlib\n'})

# Only final interface exports may participate in public name allocation.
# Deliberately reorder the interface and hide names that would otherwise claim
# a public spelling. Keep helpers opaque so the optimizer retains their uses.
regression('interface_exports', {
    'b': """let helper x = Sys.opaque_identity (x + 1)
let def_ = Sys.opaque_identity 10
let a' = Sys.opaque_identity 20
let source__dict__ = Sys.opaque_identity 30
let x = Sys.opaque_identity 40
let x = x + 2
let def = def_ + 1
let a_prime = a' + 1
let __dict__ = source__dict__ + 1
let __all__ = 45
let _visible = 46
let public_fn x = helper x
let alias = helper
exception E
module M = struct let value = 47 end
""",
    'a': """let () =
  print_int (B.public_fn 41); print_newline ();
  print_int (B.alias 42); print_newline ();
  print_int B.x; print_newline ();
  print_int B.def; print_newline ();
  print_int B.a_prime; print_newline ();
  print_int B.__dict__; print_newline ();
  print_int B.__all__; print_newline ();
  print_int B._visible; print_newline ();
  print_int B.M.value; print_newline ();
  try raise B.E with B.E -> print_endline "caught"
""",
}, b'42\n43\n42\n11\n21\n31\n45\n46\n47\ncaught\n', interfaces={
    'b': """module M : sig val value : int end
val alias : int -> int
val public_fn : int -> int
val a_prime : int
val def : int
val __dict__ : int
val __all__ : int
val _visible : int
val x : int
exception E
""",
})
probe = r'''
import ast
import B
from melange_runtime import caml_module
expected = ['M', 'alias', 'public_fn', 'a_prime', 'def_',
            'source__dict__', 'source__all__', '_visible', 'x', 'E']
assert B.__all__ == expected, B.__all__
namespace = {}
exec('from B import *', namespace)
assert set(namespace) - {'__builtins__'} == set(expected), namespace
assert namespace['public_fn'](41) == 42
assert namespace['alias'](42) == 43
assert namespace['_visible'] == 46
assert namespace['source__all__'] == 45
assert namespace['M'].value == 47
assert namespace['E'] is B.E
for hidden in ('helper', 'def_', "a'", 'source__dict__'):
    assert hidden not in B.__melange_export_names, B.__melange_export_names
    try:
        caml_module.get(B, hidden)
    except AttributeError:
        pass
    else:
        raise AssertionError(hidden)
assert not hasattr(B, 'helper')
assert set(B.__melange_export_names.values()) == set(expected)
tree = ast.parse(open('B.py').read())
# Retained helper, hidden collisions and shadowed x all have private names.
bindings = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
bindings.update(node.id for node in ast.walk(tree)
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store))
for raw in ('helper', 'def_', 'a_prime', 'source__dict__', 'x'):
    assert any(name.startswith('_mel_local_') and name.endswith('_' + raw)
               for name in bindings), (raw, bindings)
'''
run(sys.executable, '-c', 'import os; os.chdir("interface_exports")\n' + probe)
print('interface exports: star import, private helpers, export map and signature order passed')

regression('empty_interface', {
    'b': 'let helper = Sys.opaque_identity 42\nlet () = print_endline "empty initialized"\n',
    'a': 'module M = B\nlet () = print_endline "caller"\n',
}, b'empty initialized\ncaller\n', interfaces={'b': ''})
probe = '''import os
os.chdir('empty_interface')
import B
from melange_runtime import caml_module
assert B.__all__ == []
assert B.__melange_export_names == {}
namespace = {}
exec('from B import *', namespace)
assert set(namespace) == {'__builtins__'}
try:
    caml_module.get(B, 'helper')
except AttributeError:
    pass
else:
    raise AssertionError('hidden helper exposed')
'''
assert run(sys.executable, '-c', probe) == 'empty initialized\n'
print('empty interface: initialization preserved, empty star import and export map passed')

regression('shadow_exports', {
    'b': 'let x = Sys.opaque_identity 41\nlet x = x + 1\nlet y = x\n',
    'a': 'let () = print_int B.x; print_newline (); print_int B.y\n',
}, b'42\n42')
probe = '''import os
os.chdir('shadow_exports')
import B
assert B.__all__ == ['x', 'y']
namespace = {}
exec('from B import *', namespace)
assert set(namespace) == {'__builtins__', 'x', 'y'}
assert namespace['x'] == namespace['y'] == 42
assert B.__melange_export_names == {'x': 'x', 'y': 'y'}
'''
run(sys.executable, '-c', probe)
print('shadowed exports without interface: only final x and alias y published')


regression('packed_module_erased_alias', {
    'Mods': '''module L = struct let f x = x + 1 end
module type S = sig module Alias = L val i : int end
module A : S = struct module Alias = L let i = 1 end
module B : S = struct module Alias = L let i = 1 end
''',
    'Client': '''external hash : int -> int -> int -> 'a -> int = "caml_hash"
let a = Sys.opaque_identity (module Mods.A : Mods.S)
let b = Sys.opaque_identity (module Mods.B : Mods.S)
let () =
  print_endline (string_of_bool (a = b));
  print_int (compare a b); print_newline ();
  print_endline (string_of_bool (hash 10 100 0 a = hash 10 100 0 b));
  print_int (hash 10 100 0 a); print_newline ()
''',
}, b'true\n0\ntrue\n333416126\n', entry='Client')


regression('local_constructor_lifetime', {
    'a': '''let[@inline never] fresh () = let exception E in E
let () =
  for _i = 1 to 10000 do ignore (Sys.opaque_identity (fresh ())) done
''',
}, b'')
probe = '''import gc, os
os.chdir('local_constructor_lifetime')
from melange_runtime import caml_exceptions as exn
gc.collect()
baseline = dict(exn._constructor_ordinals)
ordinal = exn._next_constructor_ordinal
import A
gc.collect()
assert exn._constructor_ordinals == baseline
assert exn._next_constructor_ordinal >= ordinal + 10000
'''
assert run(sys.executable, '-c', probe) == ''
print('local constructor ordinals: compiled 10000-iteration loop retains no table entries')
