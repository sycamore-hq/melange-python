  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

# SPDX-License-Identifier: MIT

Foreign arguments are positional, optional payloads lose exactly one box, and
separate interfaces retain provenance and arity.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > FfiSupport.py <<'PY'
  > from melange_runtime import caml_option
  > calls = []
  > def pair(a, b):
  >     calls.append((a, b))
  >     return (a, b)
  > def one(x): return x
  > def is_none(x): return x is None
  > def check():
  >     assert calls == [(3, None), (None, 4), (3, 4)]
  > def factory(x): return lambda y: x + y
  > def callable_object():
  >     from types import SimpleNamespace
  >     return SimpleNamespace(fn=lambda x: x + 1)
  > PY
  $ cat > api.mli <<'ML'
  > external pair : ?a:int -> ?b:int -> unit -> int * int = "pair" [@@py.module "FfiSupport"]
  > external one : ?x:'a -> unit -> 'a = "one" [@@py.module "FfiSupport"]
  > external labelled : u:unit -> unit -> bool = "is_none" [@@py.module "FfiSupport"]
  > external required : 'a option -> bool = "is_none" [@@py.module "FfiSupport"]
  > type obj
  > external callable_object : unit -> obj = "callable_object" [@@py.module "FfiSupport"]
  > external get_fn : obj -> (int -> int) = "fn" [@@py.get]
  > type fn = int -> int
  > external factory : int -> 'a = "factory" [@@py.module "FfiSupport"]
  > ML
  $ cp api.mli api.ml
  $ melpy -I . --target python -ppx melppx -c api.mli
  $ melpy -I . --target python -ppx melppx -o Api.py api.ml
  $ cat > math.ml <<'ML'
  > let math = 42
  > ML
  $ melpy -I . --target python -o Math.py math.ml
  $ cat > main.ml <<'ML'
  > external check : unit -> unit = "check" [@@py.scope "FfiSupport"]
  > external sqrt : float -> float = "sqrt" [@@py.module "math"]
  > module List = struct let rec map f = function [] -> [] | x :: xs -> f x :: map f xs end
  > let _mel_py_0 = 42
  > let () =
  >   ignore (Api.pair ~a:3 ()); ignore (Api.pair ~b:4 ());
  >   ignore (Api.pair ~b:4 ~a:3 ()); check ();
  >   assert (Api.one ~x:() () = ());
  >   (match Api.one ~x:None () with None -> () | Some _ -> assert false);
  >   (match Api.one ~x:(Some 5) () with Some 5 -> () | _ -> assert false);
  >   assert (Api.labelled ~u:() ()); assert (not (Api.required None));
  >   let count = ref 0 in
  >   assert (Api.one ~x:7 (incr count) = 7); assert (!count = 1);
  >   let staged = Api.one ~x:8 in assert (staged () = 8);
  >   assert ((Api.factory 20 : int -> int) 22 = 42);
  >   assert (Api.get_fn (Api.callable_object ()) 41 = 42);
  >   let fs = List.map sqrt [4.; 9.] in (match fs with [a; b] -> assert (a = 2. && b = 3.) | _ -> assert false);
  >   assert (_mel_py_0 = 42 && Math.math = 42);
  >   assert (sqrt 81. = 9.);
  >   (try ignore (Api.pair ~a:(raise Exit) ()); assert false with Exit -> ());
  >   check ();
  >   print_endline "external calls ok"
  > ML
  $ melpy -I . --target python -ppx melppx -o Main.py main.ml
  $ env -u PYTHONPATH python3 -m py_compile Api.py Math.py Main.py
  $ env -u PYTHONPATH python3 -c 'import runpy, FfiSupport; runpy.run_path("Main.py", init_globals={"FfiSupport": FfiSupport})'
  external calls ok

Module paths are deduplicated and sorted before allocating reserved aliases.

  $ cat > imports.ml <<'ML'
  > external z : string -> string = "quote" [@@py.module "urllib.parse"]
  > external p : float = "pi" [@@py.module "math"]
  > external s : float -> float = "sqrt" [@@py.module "math"]
  > external b : string -> string = "basename" [@@py.module "os.path"]
  > let _mel_py_0 = 42
  > let math = 7
  > let run x = z (b x), s p, _mel_py_0, math
  > ML
  $ melpy -I . --target python -ppx melppx -o Imports.py imports.ml
  $ grep 'import .* as _mel_py_' Imports.py
      import math as _mel_py_0
      import os.path as _mel_py_1
      import urllib.parse as _mel_py_2
  $ env -u PYTHONPATH python3 -m py_compile Imports.py
  $ env -u PYTHONPATH python3 -c 'import Imports; assert Imports.run("a/b c")[0] == "b%20c"; assert Imports.source_mel_py_0 == 42; assert Imports.math == 7'

Receiver and setter operands convert optional labels, preserving required
option representations and unit setter values. Snapshot each expression once.

  $ cat > operands.ml <<'ML'
  > type obj
  > external make : unit -> obj = "SimpleNamespace" [@@py.module "types"]
  > external assign : obj -> ?x:int option -> unit = "value" [@@py.set]
  > external required : obj -> int option -> unit = "value" [@@py.set]
  > external assign_unit : obj -> unit -> unit = "value" [@@py.set]
  > external cls : ?self:string -> 'a = "__class__" [@@py.get]
  > external repr : ?self:string -> string = "__repr__" [@@py.send]
  > let absent = make ()
  > let present_none = make ()
  > let present_some = make ()
  > let required_none = make ()
  > let required_some = make ()
  > let unit_value = make ()
  > let () = assign absent ?x:None
  > let () = assign present_none ~x:None
  > let () = assign present_some ~x:(Some 5)
  > let () = required required_none None
  > let () = required required_some (Some 5)
  > let () = assign_unit unit_value ()
  > let absent_cls = cls ?self:None
  > let present_cls = cls ~self:"hi"
  > let absent_repr = repr ?self:None
  > let present_repr = repr ~self:"hi"
  > let evaluations = ref 0
  > let receiver () = incr evaluations; Some "hi"
  > let effect_cls = cls ?self:(receiver ())
  > let effect_repr = repr ?self:(receiver ())
  > let absent_receiver () = incr evaluations; None
  > let effect_absent_cls = cls ?self:(absent_receiver ())
  > let effect_absent_repr = repr ?self:(absent_receiver ())
  > let () = assert (!evaluations = 4)
  > let setter_evaluations = ref 0
  > let setter_receiver () = assert (!setter_evaluations = 0); incr setter_evaluations; absent
  > let setter_value () = assert (!setter_evaluations = 1); incr setter_evaluations; None
  > let () = assign (setter_receiver ()) ?x:(setter_value ())
  > let () = assert (!setter_evaluations = 2)
  > ML
  $ melpy -I . --target python -ppx melppx -o Operands.py operands.ml
  $ env -u PYTHONPATH python3 -m py_compile Operands.py
  $ env -u PYTHONPATH python3 - <<'PY'
  > import Operands as o
  > from melange_runtime import caml_option
  > assert o.absent.value is None
  > assert o.present_none.value is caml_option.NONE
  > assert o.present_some.value == caml_option.some(5)
  > assert o.required_none.value is caml_option.NONE
  > assert o.required_some.value == caml_option.some(5)
  > assert o.unit_value.value is None
  > assert o.absent_cls is type(None)
  > assert o.present_cls is str
  > assert o.absent_repr == 'None'
  > assert o.present_repr == "'hi'"
  > assert o.effect_cls is str and o.effect_repr == "'hi'"
  > assert o.effect_absent_cls is type(None) and o.effect_absent_repr == "None"
  > PY

Unicode module paths must preserve exact spelling instead of the NFKC spelling
used by Python import syntax. The Unicode filename is created at execution time;
sys.modules supplies a portable fallback on filesystems that merge those names.

  $ cat > unicode_imports.ml <<'ML'
  > external kelvin : int = "v" [@@py.module "Kelvin"]
  > external ascii : int = "v" [@@py.module "Kelvin"]
  > external again : int = "v" [@@py.module "Kelvin"]
  > let result = kelvin, ascii, again
  > ML
  $ melpy -I . --target python -ppx melppx -o Unicode_imports.py unicode_imports.ml
  $ env -u PYTHONPATH python3 -m py_compile Unicode_imports.py
  $ env -u PYTHONPATH python3 - <<'PY'
  > from pathlib import Path
  > import importlib, sys, types
  > source = Path('Unicode_imports.py').read_text()
  > assert source.count('import Kelvin as _mel_py_0') == 1
  > assert source.count('_mel_py_import_module(') == 1
  > assert 'from importlib import import_module as _mel_py_import_module' in source
  > assert '_mel_py_1 = _mel_py_import_module(' in source
  > ascii_path = Path('Kelvin.py')
  > unicode_path = Path('\u212aelvin.py')
  > ascii_path.write_text('v = 2\n')
  > unicode_path.write_text('v = 1\n')
  > if ascii_path.read_text() == 'v = 2\n':
  >     assert importlib.import_module('Kelvin').v == 2
  >     assert importlib.import_module('\u212aelvin').v == 1
  > else:
  >     sys.modules['Kelvin'] = types.SimpleNamespace(v=2)
  >     sys.modules['\u212aelvin'] = types.SimpleNamespace(v=1)
  > import Unicode_imports
  > assert Unicode_imports.result == (1, 2, 1)
  > PY

Unicode members and every scope component keep exact spelling for reads,
calls, methods and writes. Source bindings cannot shadow the lookup helpers.

  $ cat > MemberSupport.py <<'PY'
  > from types import SimpleNamespace as NS
  > def members(k, kelvin): return NS(**{'K': k, '\u212a': kelvin})
  > globals().update({'K': 2, '\u212a': 1})
  > calls = members(lambda x: 200 + x, lambda x: 100 + x)
  > scopes = members(members(20, 21), members(10, 11))
  > scoped_calls = members(members(lambda x: 2000+x, lambda x: 2100+x),
  >                        members(lambda x: 1000+x, lambda x: 1100+x))
  > obj = members(2, 1)
  > write_obj = members(2, 1)
  > scoped_write_obj = members(members(20, 21), members(10, 11))
  > def check():
  >     assert globals()['K'] == 2 and globals()['\u212a'] == 1
  >     assert vars(write_obj) == {'K': 2, '\u212a': 9}
  >     assert vars(vars(scoped_write_obj)['K']) == {'K': 20, '\u212a': 21}
  >     assert vars(vars(scoped_write_obj)['\u212a']) == {'K': 10, '\u212a': 99}
  > PY
  $ cat > members.ml <<'ML'
  > type obj
  > external value : int = "K" [@@py.module "MemberSupport"]
  > external call : int -> int = "K" [@@py.module "MemberSupport"] [@@py.scope "calls"]
  > external scope_value : int = "K" [@@py.module "MemberSupport"] [@@py.scope ("scopes", "K")]
  > external scope_call : int -> int = "K" [@@py.module "MemberSupport"] [@@py.scope ("scoped_calls", "K")]
  > external obj : obj = "obj" [@@py.module "MemberSupport"]
  > external calls : obj = "calls" [@@py.module "MemberSupport"]
  > external scopes : obj = "scopes" [@@py.module "MemberSupport"]
  > external scoped_calls : obj = "scoped_calls" [@@py.module "MemberSupport"]
  > external write_obj : obj = "write_obj" [@@py.module "MemberSupport"]
  > external scoped_write_obj : obj = "scoped_write_obj" [@@py.module "MemberSupport"]
  > external get : obj -> int = "K" [@@py.get]
  > external send : obj -> int -> int = "K" [@@py.send]
  > external set : obj -> int -> unit = "K" [@@py.set]
  > external scoped_get : obj -> int = "K" [@@py.get] [@@py.scope "K"]
  > external scoped_send : obj -> int -> int = "K" [@@py.send] [@@py.scope "K"]
  > external scoped_set : obj -> int -> unit = "K" [@@py.set] [@@py.scope "K"]
  > external global_value : int = "v" [@@py.scope "K"]
  > external global_call : int -> int = "K" [@@py.scope ("K", "calls")]
  > external check : unit -> unit = "check" [@@py.module "MemberSupport"]
  > let getattr = 42
  > let setattr = 43
  > let globals = 44
  > let caml_ffi = 45
  > let result = set write_obj 9
  > let scoped_result = scoped_set scoped_write_obj 99
  > let () =
  >   assert (value = 1); assert (call 3 = 103);
  >   assert (scope_value = 11); assert (scope_call 3 = 1103);
  >   assert (get obj = 1); assert (send calls 3 = 103);
  >   assert (scoped_get scopes = 11); assert (scoped_send scoped_calls 3 = 1103);
  >   assert (global_value = 1); assert (global_call 3 = 103);
  >   let getattr = 4 in let setattr = 5 in
  >   assert (send calls getattr = 104); assert (get obj + setattr = 6);
  >   check ()
  > ML
  $ melpy -I . --target python -ppx melppx -o Members.py members.ml
  $ env -u PYTHONPATH python3 -m py_compile Members.py
  $ env -u PYTHONPATH python3 - <<'PY'
  > import runpy
  > from types import SimpleNamespace as NS
  > import MemberSupport as support
  > source = open('Members.py').read()
  > assert '.K' not in source
  > assert 'caml_ffi.get_global(' in source
  > assert 'globals()' not in source
  > assert 'caml_ffi.set_attribute(' in source
  > result = runpy.run_path('Members.py', init_globals={
  >     'K': NS(v=2, calls=support.calls), '\u212a': NS(v=1, calls=support.calls)})
  > assert result['result'] is None and result['scoped_result'] is None
  > assert result['getattr_'] == 42 and result['setattr_'] == 43
  > assert result['globals_'] == 44 and result['caml_ffi_'] == 45
  > import builtins
  > setattr(builtins, '\u212a', NS(v=1, calls=support.calls))
  > try:
  >     runpy.run_path('Members.py', init_globals={'K': NS(v=2, calls=support.calls)})
  > finally:
  >     delattr(builtins, '\u212a')
  > PY

Standalone Unicode roots use the executing frame without calling a global
named globals, and honor its custom __builtins__ dictionary or module.

  $ cat > probe.ml <<'ML'
  > external v : int = "v" [@@py.scope "K"]
  > let result = v
  > ML
  $ melpy -I . --target python -ppx melppx -o Probe.py probe.ml
  $ env -u PYTHONPATH python3 -m py_compile Probe.py
  $ env -u PYTHONPATH python3 - <<'PY'
  > import builtins, types
  > from pathlib import Path
  > code = compile(Path('Probe.py').read_text(), 'Probe.py', 'exec')
  > root = types.SimpleNamespace(v=42)
  > ns = {'__name__': 'Probe', 'globals': 0, '\u212a': root}
  > exec(code, ns)
  > assert ns['result'] == 42
  > custom = {**vars(builtins), '\u212a': root}
  > ns = {'__name__': 'Probe', 'globals': 0, '__builtins__': custom}
  > exec(code, ns)
  > assert ns['result'] == 42
  > module = types.ModuleType('custom_builtins')
  > vars(module).update(custom)
  > ns = {'__name__': 'Probe', 'globals': 0, '__builtins__': module}
  > exec(code, ns)
  > assert ns['result'] == 42
  > PY
