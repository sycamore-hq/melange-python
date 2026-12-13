# SPDX-License-Identifier: MIT

Foreign arguments are positional, optional payloads lose exactly one box, and
separate interfaces retain provenance and arity.

  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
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
