  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

# SPDX-License-Identifier: MIT

Compile the public library as a separately installed dependency. Runtime imports
use the installed local runtime with no PYTHONPATH.

  $ export MELANGELIB="../../lib/py:../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cp ../../lib/py/Py.py .
  $ cat > Foreign.py <<'PY'
  > def value_error(x): return int(x)
  > def callback(f): return f(None)
  > def canonical(code, text): return text == ("é" if code == 0 else chr(0xdcff))
  > def recurse(): return recurse()
  > def message(code):
  >     raise ValueError(chr(0xdcc3) + chr(0xdca9) if code == 0 else chr(0xdcff))
  > def control(code):
  >     if code == 0: raise KeyboardInterrupt()
  >     raise SystemExit(7)
  > class Broken(Exception):
  >     def __str__(self): raise ValueError("broken string")
  > def broken(): raise Broken()
  > class Bad:
  >     def __getattribute__(self, name): raise AttributeError("lookup")
  >     def __setattr__(self, name, value): raise AttributeError("assignment")
  > bad = Bad()
  > PY
  $ cat > Marked.py <<'PY'
  > __melange_compiled__ = True
  > def recurse(): return recurse()
  > PY
  $ cat > b.ml <<'ML'
  > external parse : string -> int = "value_error" [@@py.module "Foreign"]
  > external callback : (unit -> unit) -> unit = "callback" [@@py.module "Foreign"]
  > external marked_recurse : unit -> unit = "recurse" [@@py.module "Marked"]
  > external recurse : unit -> unit = "recurse" [@@py.module "Foreign"]
  > external canonical : int -> string -> bool = "canonical" [@@py.module "Foreign"]
  > external message : int -> unit = "message" [@@py.module "Foreign"]
  > external broken : unit -> unit = "broken" [@@py.module "Foreign"]
  > external control : int -> unit = "control" [@@py.module "Foreign"]
  > type obj
  > external bad : obj = "bad" [@@py.module "Foreign"]
  > external get : obj -> int = "value" [@@py.get]
  > external set : obj -> int -> unit = "value" [@@py.set]
  > external send : obj -> unit = "method" [@@mel.send]
  > external scoped_get : obj -> int = "value" [@@py.get] [@@py.scope "nested"]
  > external scoped_set : obj -> int -> unit = "value" [@@py.set] [@@py.scope "nested"]
  > external scoped_send : obj -> unit = "method" [@@py.send] [@@py.scope "nested"]
  > external module_call : unit -> unit = "missing" [@@mel.module "Foreign"]
  > let module_value () =
  >   let module M = struct external v : int = "missing" [@@py.module "Foreign"] end in M.v
  > external global : unit -> unit = "call" [@@py.scope "missing_global"]
  > let run_control code = control code
  > let fail () = ignore (parse "x")
  > ML
  $ melpy --target python -ppx melppx -I . -o B.py b.ml
  $ cat > a.ml <<'ML'
  > exception Custom of int
  > let expect name f =
  >   try f (); assert false with
  >   | Py.Exn.Error e -> assert (Py.Exn.name e = name)
  > let rec deep x = 1 + deep (x + 1)
  > let f () = ignore (deep 0)
  > let rec deep_string s = let n = int_of_string s in n + deep_string s
  > let f_string () = ignore (deep_string "1")
  > let check g =
  >   try g (); assert false with
  >   | Stack_overflow -> print_endline "Stack_overflow"
  >   | Py.Exn.Error _ -> assert false
  > let () =
  >   check f; check (fun () -> B.callback f);
  >   check f_string; check (fun () -> B.callback f_string);
  >   expect "RecursionError" B.marked_recurse;
  >   expect "RecursionError" (fun () -> B.callback B.recurse);
  >   (try B.message 0; assert false with Py.Exn.Error e -> assert (B.canonical 0 (Py.Exn.message e)));
  >   (try B.message 1; assert false with Py.Exn.Error e -> assert (B.canonical 1 (Py.Exn.message e)));
  >   expect "ValueError" B.fail;
  >   expect "RecursionError" B.recurse;
  >   (try B.broken (); assert false with Py.Exn.Error e -> assert (Py.Exn.message e = "_"));
  >   (try B.callback (fun () -> raise (Custom 42)); assert false with Custom 42 -> ());
  >   (try B.callback (fun () -> raise Not_found); assert false with Not_found -> ());
  >   (try ignore (B.parse (raise Exit)); assert false with Exit -> ());
  >   expect "AttributeError" (fun () -> ignore (B.get B.bad));
  >   expect "AttributeError" (fun () -> B.set B.bad 1);
  >   expect "AttributeError" (fun () -> B.send B.bad);
  >   expect "AttributeError" (fun () -> ignore (B.scoped_get B.bad));
  >   expect "AttributeError" (fun () -> B.scoped_set B.bad 1);
  >   expect "AttributeError" (fun () -> B.scoped_send B.bad);
  >   expect "AttributeError" B.module_call;
  >   expect "AttributeError" (fun () -> ignore (B.module_value ()));
  >   expect "NameError" B.global;
  >   print_endline "foreign exceptions ok"
  > ML
  $ melpy --target python -ppx melppx -I . -o A.py a.ml
  $ cat > uncaught.ml <<'ML'
  > let () = B.fail ()
  > ML
  $ melpy --target python -I . -o Uncaught.py uncaught.ml
  $ env -u PYTHONPATH python3 -m py_compile Py.py B.py A.py Uncaught.py Marked.py Foreign.py
  $ env -u PYTHONPATH python3 A.py
  Stack_overflow
  Stack_overflow
  Stack_overflow
  Stack_overflow
  foreign exceptions ok
  $ env -u PYTHONPATH python3 Uncaught.py
  Fatal error: exception Py.Exn.Error(ValueError: invalid literal for int() with base 10: 'x')
  [2]

Imports propagate the wrapper; process-control exceptions retain identity and
status. Reloading the compiled library must never allocate a second ID.

  $ env -u PYTHONPATH python3 - <<'PY'
  > import importlib
  > import B, Py
  > from melange_runtime import caml_exceptions as exn
  > canonical = exn.PY_EXN_ERROR_ID
  > importlib.reload(Py)
  > assert Py.Exn.Error is canonical
  > import A
  > try:
  >     import Uncaught
  > except exn.CamlError as error:
  >     assert error.value["MEL_EXN_ID"] is canonical
  > else:
  >     assert False
  > for code, kind in [(0, KeyboardInterrupt), (1, SystemExit)]:
  >     try:
  >         B.run_control(code)
  >     except kind as error:
  >         if code: assert error.code == 7
  >     else:
  >         assert False
  > PY
  Stack_overflow
  Stack_overflow
  Stack_overflow
  Stack_overflow
  foreign exceptions ok


Saved foreign exceptions and failed futures keep their origin on repeated calls.
A future that ran an OCaml callback retains the callback's Stack_overflow.

  $ cat > Reused.py <<'PY'
  > def recurse(): return recurse()
  > try: recurse()
  > except RecursionError as e: saved = e
  > def fail(): raise saved
  > PY
  $ cat > FutureSupport.py <<'PY'
  > from concurrent.futures import ThreadPoolExecutor
  > from Reused import recurse
  > with ThreadPoolExecutor(max_workers=1) as pool:
  >     future = pool.submit(recurse)
  > def callback_future(f):
  >     with ThreadPoolExecutor(max_workers=1) as pool:
  >         future = pool.submit(f, None)
  >     return future
  > PY
  $ cat > reused.ml <<'ML'
  > external fail : unit -> unit = "fail" [@@py.module "Reused"]
  > type future
  > external future : future = "future" [@@py.module "FutureSupport"]
  > external callback_future : (unit -> unit) -> future = "callback_future" [@@py.module "FutureSupport"]
  > external result : future -> unit = "result" [@@py.send]
  > let check f =
  >   try f (); assert false with
  >   | Stack_overflow -> assert false
  >   | Py.Exn.Error e -> print_endline (Py.Exn.name e)
  > let rec deep s = let n = int_of_string s in n + deep s
  > let () =
  >   check fail; check fail;
  >   check (fun () -> result future); check (fun () -> result future);
  >   let ocaml = callback_future (fun () -> ignore (deep "1")) in
  >   let stack () = try result ocaml; assert false with Stack_overflow -> print_endline "Stack_overflow" in
  >   stack (); stack ()
  > ML
  $ melpy --target python -ppx melppx -I . -o Reused_main.py reused.ml
  $ env -u PYTHONPATH python3 -m py_compile Reused.py FutureSupport.py Reused_main.py
  $ env -u PYTHONPATH python3 Reused_main.py
  RecursionError
  RecursionError
  RecursionError
  RecursionError
  Stack_overflow
  Stack_overflow


An unrelated compilation unit named Py retains generative constructor identity.
Compile without the authentic py library on its search path.

  $ mkdir unrelated
  $ cat > unrelated/py.ml <<'ML'
  > module Exn = struct exception Error of int end
  > external parse : string -> int = "int" [@@py.module "builtins"]
  > let () = try ignore (parse "x") with Exn.Error _ -> print_endline "caught"
  > ML
  $ export MELANGELIB="$(pwd)/../../stdlib-py/dist:$(pwd)/../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ (cd unrelated && melpy --target python -ppx melppx -o Py.py py.ml)
  $ env -u PYTHONPATH python3 -m py_compile unrelated/Py.py
  $ cp -RL melange_runtime unrelated/
  $ cp ../../stdlib-py/dist/*.py unrelated/
  $ env -u PYTHONPATH python3 unrelated/Py.py
  Fatal error: exception Py.Exn.Error(ValueError: invalid literal for int() with base 10: 'x')
  [2]
