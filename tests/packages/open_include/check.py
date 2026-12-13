# SPDX-License-Identifier: MIT
"""Separate-unit open/include/alias contracts, including direct Python imports."""
import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys

for variable in ('MELANGELIB', 'PYTHONPATH'):
    os.environ[variable] = os.pathsep.join(
        str(Path(p).resolve()) for p in os.environ[variable].split(os.pathsep))
compiler = str(Path(sys.argv[1]).resolve())


def run(*args):
    return subprocess.check_output(args)


def case(name, sources, probe, interfaces=None, flags=()):
    root = Path.cwd()
    Path(name).mkdir()
    os.chdir(name)
    interfaces = interfaces or {}
    for unit, source in sources.items():
        Path(unit + '.ml').write_text(source)
        if unit in interfaces:
            Path(unit + '.mli').write_text(interfaces[unit])
            run(compiler, '--target', 'python', '-I', '.', '-c',
                '-o', unit.capitalize() + '.cmi', unit + '.mli', *flags)
        run(compiler, '--target', 'python', '-I', '.', '-o',
            unit.capitalize() + '.py', unit + '.ml', *flags)
        ast.parse(Path(unit.capitalize() + '.py').read_text())
    output = run(sys.executable, 'A.py')
    run(sys.executable, '-c', probe)
    Path('native').mkdir()
    for path in Path('.').glob('*.ml*'):
        shutil.copyfile(path, Path('native') / path.name)
    os.chdir('native')
    assert run('ocamlc', '-version').strip() == b'5.3.0'
    for unit in sources:
        if unit in interfaces:
            run('ocamlc', '-c', unit + '.mli', *flags)
        run('ocamlc', '-c', unit + '.ml', *flags)
    run('ocamlc', '-o', 'program', *(u + '.cmo' for u in sources))
    native = run('./program')
    assert output == native, (name, output, native)
    os.chdir(root)
    print(name + ': Python stdout matches native OCaml 5.3.0 byte-for-byte; Python imports passed')


base = '''let () = print_endline "B initialized"
let x = Sys.opaque_identity 21
let f x = x + 1
let def = 31
let x' = 32
let x_prime = 33
let __dict__ = 34
let _visible = 35
let helper x = x + 2
let ( ++ ) a b = a + b
exception E
 type t = K of int | Z
module N = struct let y = 36 end
'''
case('open_include', {
    'b': base,
    'c': 'include B\nlet x = 99\n',
    'filtered': 'include B\n',
    'local': '''module M = struct let f x = x + 10 let x = 40 end
include M
module Alias = B
module Included = struct include Alias end
module Rich = struct
 type t = K of int | Z
 exception E
 let ( ++ ) a b = a + b
 module N = struct let y = 42 end
end
let rich = let open Rich in
 try raise E with E -> match K (N.y ++ 1) with K n -> n | Z -> 0
let rich_dotted = Rich.(match K (N.y ++ 2) with K n -> n | Z -> 0)
open M
let value = f x
let local_open = let open M in f x
let dotted = M.(f x)
''',
    'a': '''open B
let first = f x
let local = let open B in f (x ++ 1)
let dotted = B.(f (x ++ 2))
open C
let second = x
let x = 100
let () =
 print_int first; print_newline (); print_int local; print_newline ();
 print_int dotted; print_newline (); print_int second; print_newline ();
 print_int x; print_newline (); print_int (C.f C.x); print_newline ();
 print_int C.x'; print_newline (); print_int C.x_prime; print_newline ();
 print_int C.def; print_newline (); print_int C.__dict__; print_newline ();
 print_int C.N.y; print_newline (); print_int (Filtered.f Filtered.x); print_newline ();
 print_int Local.value; print_newline (); print_int Local.local_open; print_newline ();
 print_int Local.dotted; print_newline (); print_int (Local.f Local.x); print_newline ();
 print_int Local.Included.N.y; print_newline ();
 print_int Local.rich; print_newline (); print_int Local.rich_dotted; print_newline ();
 (match K 42 with K n -> print_int n | Z -> ()); print_newline ();
 try raise E with B.E -> print_endline "caught"
''',
}, '''import B, C, Filtered, Local
from melange_runtime import caml_module
assert C.f(41) == 42 and C.x == 99
assert set(C.__all__) == set(B.__all__)
assert C.__melange_export_names == B.__melange_export_names
for raw in ("x'", 'x_prime', 'def', '__dict__', '_visible', 'N', 'E', '++'):
    assert caml_module.get(C, raw) == caml_module.get(B, raw)
ns = {}
exec('from C import *', ns)
assert set(ns) - {'__builtins__'} == set(C.__all__)
assert ns['f'](41) == 42
assert Filtered.__all__ == ['f', 'x']
assert Filtered.__melange_export_names == {'f': 'f', 'x': 'x'}
assert 'helper' not in Filtered.__all__
assert Local.f(32) == 42 and Local.x == 40
assert Local.Included.f(41) == 42
''', interfaces={'filtered': 'val f : int -> int\nval x : int\n'})

for flags in ((), ('-no-alias-deps',)):
    case('aliases' + ('_no_deps' if flags else ''), {
        'b': base,
        'aliases': 'module B_alias = B\nmodule M1 = B_alias\nmodule M2 = M1\nmodule B = B\n',
        'constrained': 'module M : sig val f : int -> int end = B\n',
        'specified': 'module M = B\n',
        'hidden': 'module M = B\n',
        'empty': '',
        'included': 'include Aliases.B_alias\n',
        'a': '''let () = print_int (Aliases.B_alias.f 41); print_newline ();
 print_int (Aliases.M2.f 42); print_newline ();
 print_int (Constrained.M.f 43); print_newline ();
 print_int (Specified.M.f 44); print_newline ();
 print_int (Included.f 45); print_newline ()
''',
    }, '''import Aliases, Constrained, Specified, Hidden, Empty, Included
assert Aliases.__all__ == ['B_alias', 'M1', 'M2', 'B'], Aliases.__all__
assert Aliases.__melange_export_names == {n: n for n in Aliases.__all__}
assert Aliases.B_alias.f(41) == Aliases.M1.f(41) == Aliases.M2.f(41) == 42
ns = {}
exec('from Aliases import *', ns)
assert set(ns) - {'__builtins__'} == set(Aliases.__all__)
assert ns['B_alias'].f(41) == ns['B'].f(41) == 42
assert Constrained.M.f(41) == Specified.M.f(41) == Included.f(41) == 42
for unit in (Hidden, Empty):
    assert unit.__all__ == [] and unit.__melange_export_names == {}
''', interfaces={'specified': 'module M = B\n', 'hidden': ''}, flags=flags)

case('alias_paths', {
    'b': 'module N = struct let f x = x + 1 end\n',
    'aliases': "module N = B.N\nmodule M' = B\nmodule M_prime = B\nmodule Prelude = Stdlib\n",
    'a': 'let () = print_int (Aliases.N.f 41); print_newline (); Aliases.Prelude.print_endline "alias"\n',
}, '''import Aliases
assert Aliases.N.f(41) == 42
assert Aliases.__all__ == ['N', 'M_prime', 'M_prime_', 'Prelude']
assert Aliases.__melange_export_names["M'"] == 'M_prime'
assert Aliases.__melange_export_names['M_prime'] == 'M_prime_'
assert Aliases.M_prime.N.f(41) == Aliases.M_prime_.N.f(41) == 42
''')
