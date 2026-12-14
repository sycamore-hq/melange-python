  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

Reject before optimization, including unused and nested recursive declarations.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > recursive.ml <<'ML'
  > module rec A : sig val f : int -> int end = struct
  >   let f x = if x = 0 then 0 else B.f (x - 1)
  > end and B : sig val f : int -> int end = struct
  >   let f x = A.f x
  > end
  > ML
  $ melpy --target python -o Recursive.py recursive.ml > diagnostic 2>&1
  [2]
  $ tail -1 diagnostic
  Error: melange-python: unsupported construct recursive modules (module rec)
  $ test ! -f Recursive.py
  $ cat > nested.ml <<'ML'
  > let () = let module Unused = struct
  >   module rec A : sig val f : unit -> unit end = struct let f () = A.f () end
  > end in ()
  > ML
  $ melpy --target python -o Nested.py nested.ml > diagnostic 2>&1
  [2]
  $ tail -1 diagnostic
  Error: melange-python: unsupported construct recursive modules (module rec)
  $ test ! -f Nested.py
