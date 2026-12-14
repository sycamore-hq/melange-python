SPDX-License-Identifier: MIT

Classification is Python-only, deterministic, and does not alter emission.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > groups.ml <<'ML'
  > let rec even n = n = 0 || odd (n - 1)
  > and odd n = n <> 0 && even (n - 1)
  > let rec f n = if n = 0 then 0 else g (n - 1)
  > and g n = if n = 0 then 1 else h (n - 1)
  > and h n = if n = 0 then 2 else f (n - 1)
  > let rec bad n = if n = 0 then 0 else 1 + worse (n - 1)
  > and worse n = if n = 0 then 1 else bad (n - 1)
  > let use fn = fn 2
  > let result = use even
  > ML
  $ melpy --target python -o groups.py groups.ml 2>quiet
  $ test ! -s quiet
  $ cp groups.py plain.py
  $ MELPY_DEBUG_TCO=1 melpy --target python -o groups.py groups.ml 2>debug
  $ cat debug
  TCO group 1 [even/1, odd/1]: eligible mutual tail-call group; outside-direct-calls=[even, odd]
  TCO group 2 [f/1, g/1, h/1]: eligible mutual tail-call group; outside-direct-calls=[f, g, h]
  TCO group 3 [bad/1, worse/1]: ineligible: non-tail call; outside-direct-calls=[bad, worse]
  $ cmp plain.py groups.py
  $ MELPY_DEBUG_TCO=1 melpy --target python -o groups.py groups.ml 2>again
  $ cmp debug again
  $ export MELANGELIB="../../compiler/jscomp/stdlib/.stdlib.objs/melange:../../compiler/jscomp/runtime/.js.objs/melange"
  $ melpy --target js -o groups.js groups.ml 2>js-quiet
  $ cp groups.js plain.js
  $ MELPY_DEBUG_TCO=1 melpy --target js -o groups.js groups.ml 2>js-debug
  $ test ! -s js-debug
  $ cmp plain.js groups.js

Disjoint cycles in one declaration remain independent even if one is non-tail.
A surrounding function does not make a direct local call a closure capture.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ cat > disjoint.ml <<'ML'
  > let rec even n = n = 0 || odd (n - 1)
  > and odd n = n <> 0 && even (n - 1)
  > and a n = if n = 0 then 0 else 1 + b (n - 1)
  > and b n = if n = 0 then 1 else c (n - 1)
  > and c n = if n = 0 then 2 else a (n - 1)
  > and helper n = n + 1
  > let local n =
  >   let rec even x = x = 0 || odd (x - 1)
  >   and odd x = x <> 0 && even (x - 1) in
  >   even n
  > ML
  $ MELPY_DEBUG_TCO=1 melpy --target python -o disjoint.py disjoint.ml
  TCO group 1 [even/1, odd/1]: eligible mutual tail-call group; outside-direct-calls=[even, odd]
  TCO group 2 [a/1, b/1, c/1]: ineligible: non-tail call; outside-direct-calls=[a, b, c]
  TCO group 3 [even/1, odd/1]: eligible mutual tail-call group; outside-direct-calls=[]
