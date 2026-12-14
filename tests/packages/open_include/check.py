# SPDX-License-Identifier: MIT
"""Separate-unit open/include/alias contracts, including direct Python imports."""
import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys

os.environ["MELANGELIB"] = os.pathsep.join(
    str(Path(p).resolve()) for p in os.environ["MELANGELIB"].split(os.pathsep))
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
    return subprocess.check_output(args)


def case(name, sources, probe, interfaces=None, flags=(), native_omit=()):
    root = Path.cwd()
    Path(name).mkdir()
    run(sys.executable, str(installer), str(runtime), name)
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
    run('ocamlc', '-o', 'program', *(u + '.cmo' for u in sources if u not in native_omit))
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

# Unused aliases must neither import missing implementations nor run effects.
case('lazy_alias_map', {
    'b': 'let () = print_endline "B"\nlet x = 42\n',
    'alias_map': 'module B = B\nlet n = 3\n',
    'a': 'let () = print_endline "M"; print_int Alias_map.n\n',
}, '''import sys
import Alias_map
assert 'B' not in sys.modules
assert Alias_map.n == 3
assert 'B' not in vars(Alias_map)
b = Alias_map.B
import B
assert b is B and Alias_map.B is B
assert vars(Alias_map)['B'] is B
assert B.x == 42
from pathlib import Path
import shutil
Path('lazy_pkg').mkdir()
Path('lazy_pkg/__init__.py').touch()
for unit in ('B', 'Alias_map'):
    shutil.copyfile(unit + '.py', 'lazy_pkg/' + unit + '.py')
for module in Path('.').glob('*.py'):
    shutil.copyfile(module, 'lazy_pkg/' + module.name)
import lazy_pkg.Alias_map as packaged
assert 'lazy_pkg.B' not in sys.modules
assert packaged.B.x == 42
import lazy_pkg.B as sibling
assert packaged.B is sibling and sibling is not B
try:
    Alias_map.unknown
except AttributeError:
    pass
else:
    raise AssertionError('unknown alias resolved')
''', flags=('-no-alias-deps',), native_omit=('b',))

# A wrapper needs only the target interface; its implementation can be absent.
case('missing_alias_target', {
    'pkg__foo': 'let x = 42\n',
    'pkg__': 'module Foo = Pkg__foo\n',
    'a': 'module W = Pkg__\nlet () = print_endline "wrapper"\n',
}, '''from pathlib import Path
Path('Pkg__foo.py').unlink()
import Pkg__
assert Pkg__.__all__ == ['Foo']
assert 'Foo' not in vars(Pkg__)
''', flags=('-no-alias-deps',), native_omit=('pkg__foo',))

for flags in ((), ('-no-alias-deps',)):
    case('nested_alias' + ('_lazy' if flags else ''), {
        'b': 'let () = print_endline "B"\nlet x = 42\n',
        'nested': '''module Sub = struct
 module M = B
 let n = 2
 module Inner = struct module Again = M end
 module Own = struct let x = 43 end
 module Local_alias = Own
 module Deep = struct module Saved = Own end
end
''',
        'a': 'let () = print_int Nested.Sub.M.x; print_newline (); print_int Nested.Sub.Inner.Again.x\n',
    }, '''import sys
import Nested
''' + ("assert 'B' not in sys.modules\n" if flags else "assert 'B' in sys.modules\n") + '''assert Nested.Sub.n == 2
assert Nested.Sub.Local_alias is Nested.Sub.Own
assert Nested.Sub.Deep.Saved is Nested.Sub.Own
assert Nested.Sub.Deep.Saved.x == 43
assert Nested.Sub.M.x == Nested.Sub.Inner.Again.x == 42
import B
assert Nested.Sub.M is Nested.Sub.Inner.Again is B
''', flags=flags)

case('exception_module_namespace', {
    'b': 'let x = 42\n',
    'dual': 'exception M\nmodule M = B\nlet n = 2\nlet check () = try raise M with M -> n\n',
    'a': 'let () = print_int Dual.M.x; print_newline (); print_int (Dual.check ())\n',
}, '''import Dual, B
assert Dual.__all__ == ['M', 'M_', 'n', 'check'], Dual.__all__
assert len(set(Dual.__all__)) == len(Dual.__all__)
assert all(hasattr(Dual, name) for name in Dual.__all__)
assert all(hasattr(Dual, name) for name in Dual.__melange_export_names.values())
assert Dual.M_ is B
ns = {}
exec('from Dual import *', ns)
assert set(ns) - {'__builtins__'} == set(Dual.__all__)
''')

case('nested_namespace_collision', {
    'b': 'let x = 42\n',
    'nested': 'module Sub = struct exception M module M = B let n = 2 end\n',
    'a': 'let () = print_int Nested.Sub.M.x; print_newline (); print_int Nested.Sub.n\n',
}, """import Nested, B
assert Nested.Sub.__all__ == ['M', 'M_', 'n']
assert Nested.Sub.M_ is B
assert Nested.Sub.M is not B
assert all(hasattr(Nested.Sub, name) for name in Nested.Sub.__all__)
""")

case('nested_sanitized_alias_collision', {
    'b': 'let x = 42\n',
    'nested': "module Sub = struct module M' = B module M_prime = struct let x = 99 end end\n",
    'a': "let () = print_int Nested.Sub.M'.x; print_newline (); print_int Nested.Sub.M_prime.x\n",
}, """import Nested, B
assert Nested.Sub.M_prime is B
assert Nested.Sub.M_prime_.x == 99
""", flags=('-no-alias-deps',))

case('shared_constrained_view', {
    'b': 'let x = 42\n',
    'origin': 'module Sub = struct module M = B let x = 1 let y = 2 end\n',
    'thin': 'module S : sig module M = B val x : int end = Origin.Sub\n',
    'a': 'let () = print_int Thin.S.x; print_newline (); print_int Thin.S.M.x; print_newline (); print_int Origin.Sub.y\n',
}, """import Origin
original = Origin.Sub
assert original.y == 2
import Thin
assert Origin.Sub is original and original.y == 2
assert Thin.S is not original
assert Thin.S.x == 1 and Thin.S.M.x == 42
assert not hasattr(Thin.S, 'y')
assert Thin.S.__all__ == ['M', 'x']
""")

for flags in ((), ('-no-alias-deps',)):
    case('named_signature' + ('_lazy' if flags else ''), {
        'b': 'let x = 42\n',
        'named': 'module type S = sig module M = B val n : int end\nmodule Sub : S = struct module M = B let n = 2 end\n',
        'named_view': 'module Sub : Named.S = Named.Sub\n',
        'a': 'let () = print_int Named.Sub.M.x; print_newline (); print_int Named_view.Sub.M.x\n',
    }, """import Named, Named_view, B
assert Named.Sub.M is B and Named.Sub.M.x == 42
assert Named_view.Sub.M is B and Named_view.Sub.n == 2
assert Named_view.Sub is Named.Sub
""", flags=flags)

case('separate_exception_module_namespace', {
    'b': 'let x = 42\n',
    'dual': 'exception M\nmodule M = B\nlet n = 2\n',
    'a': 'let () = try raise Dual.M with Dual.M -> print_int Dual.M.x\n',
}, """import Dual, B
assert Dual.M_ is B and Dual.n == 2
""")

case('nested_separate_exception_namespace', {
    'b': 'let x = 42\n',
    'dual': 'module Sub = struct exception M module M = B end\n',
    'a': 'let () = try raise Dual.Sub.M with Dual.Sub.M -> print_int Dual.Sub.M.x\n',
}, """import Dual, B
assert Dual.Sub.M_ is B
""")

case('reversed_exception_namespace', {
    'b': 'let x = 42\n',
    'dual': 'module M = B\nexception M\n',
    'a': 'let () = try raise Dual.M with Dual.M -> print_int Dual.M.x\n',
}, """import Dual, B
assert Dual.M is B
""")

case('alias_signature_identity', {
    'b': 'let x = 42\n',
    'origin': 'module M = B\nlet x = 1\n',
    'identity': 'module type S = sig module M = B val x : int end\nmodule Id (X : S) = X\nmodule R = Id (Origin)\n',
    'a': 'let () = print_int Identity.R.M.x\n',
}, """import Identity, Origin
assert Identity.R is Origin
""")

case('named_signature_interface', {
    'b': 'let x = 42\n',
    'named': 'module type S = sig module M = B val n : int end\nmodule Sub : S = struct module M = B let n = 2 end\n',
    'a': 'let () = print_int Named.Sub.M.x\n',
}, """import Named, B
assert Named.Sub.M is B and Named.Sub.n == 2
""", interfaces={'named': 'module type S = sig module M = B val n : int end\nmodule Sub : S\n'})

case('alias_to_duplicate_namespace', {
    'b': 'let x = 42\n',
    'dual': 'module Sub = struct exception M module M = B end\n',
    'other': 'module Saved = Dual.Sub.M\n',
    'a': 'let () = print_int Other.Saved.x\n',
}, """import Other, B
assert Other.Saved is B
""")

case('constraint_hides_last_alias', {
    'b': 'let x = 42\n',
    'origin': 'module Sub = struct module M = B let x = 1 let y = 2 end\nmodule Outer = struct module S = Sub end\n',
    'thin': 'module S : sig val x : int val y : int end = Origin.Sub\nmodule Outer : sig module S : sig val x : int val y : int end end = Origin.Outer\nmodule Same = Origin.Sub\nmodule Id (X : module type of Origin.Sub) = X\nmodule Passed = Id (Origin.Sub)\n',
    'a': 'let () = print_int Thin.S.x; print_newline (); print_int Thin.Outer.S.y; print_newline (); print_int Origin.Sub.M.x\n',
}, """import os
assert 'PYTHONPATH' not in os.environ
import Origin, Thin
assert Thin.S.__all__ == ['x', 'y']
assert Thin.Outer.S.__all__ == ['x', 'y']
assert Thin.S.__melange_export_names == {'x': 'x', 'y': 'y'}
for view in (Thin.S, Thin.Outer.S):
    assert view.x == 1 and view.y == 2
    try:
        view.M
    except AttributeError:
        pass
    else:
        raise AssertionError('hidden module alias leaked')
assert Origin.Sub.M.x == Origin.Outer.S.M.x == 42
assert Origin.Sub.__all__ == ['M', 'x', 'y']
assert Thin.Same is Thin.Passed is Origin.Sub
""")

case('same_unit_identity', {
    'b': 'let x = 42\n',
    'local': 'module Orig = struct module M = B let x = 1 end\nmodule Id (X : module type of Orig) = X\nmodule R = Id (Orig)\nmodule Same = Orig\nmodule Narrow : sig val x : int end = Orig\n',
    'consumer': 'module type S = module type of Local.Orig\nlet same = (module Local.Orig : S) == (module Local.R : S)\nlet () = print_endline (string_of_bool same)\n',
    'a': 'let () = assert Consumer.same\n',
}, """import Local
assert Local.R is Local.Orig is Local.Same
assert Local.Orig.M.x == 42
assert Local.Narrow is not Local.Orig
assert Local.Narrow.__all__ == ['x'] and Local.Narrow.x == 1
assert not hasattr(Local.Narrow, 'M')
""")

case('same_unit_nested_identity', {
    'b': 'let x = 42\n',
    'local': 'module Orig = struct module Own = struct let x = 42 end module M = B let x = 1 end\nmodule Id (X : module type of Orig) = X\nmodule R = Id (Orig)\nmodule Same = Orig\n',
    'consumer': 'module type S = module type of Local.Orig\nlet same = (module Local.Orig : S) == (module Local.R : S)\nlet () = print_endline (string_of_bool same)\n',
    'a': 'let () = assert Consumer.same\n',
}, """import Local
assert Local.R is Local.Orig is Local.Same
assert Local.R.Own.x == Local.R.M.x == 42
""")

for interface in (False, True):
    case('packed_identity' + ('_narrow_first' if interface else ''), {
        'b': 'let x = 42\n',
        'local': 'module Orig = struct module M = B let x = 1 end\nmodule Id (X : module type of Orig) = X\nmodule R = Id (Orig)\nmodule Same = Orig\nmodule type S = module type of Orig\nlet packed = (module R : S)\nmodule Narrow : sig val x : int end = Orig\n',
        'consumer': 'let same = Local.packed == (module Local.Orig : Local.S)\nlet () = print_endline (string_of_bool same)\n',
        'a': 'let () = assert Consumer.same\n',
    }, """import Local
assert Local.packed is Local.Orig is Local.R is Local.Same
assert Local.packed.M.x == 42
assert Local.Narrow is not Local.Orig
assert Local.Narrow.__all__ == ['x'] and Local.Narrow.x == 1
assert not hasattr(Local.Narrow, 'M')
""", interfaces={'local': 'module Narrow : sig val x : int end\nmodule Orig : sig module M = B val x : int end\nmodule R : module type of Orig\nmodule Same = Orig\nmodule type S = module type of Orig\nval packed : (module S)\n'} if interface else None)
