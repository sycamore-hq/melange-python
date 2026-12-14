<!-- SPDX-License-Identifier: MIT -->
# Python Belt bootstrap (NAT-822)

Run these under `opam exec --switch=melange-python --`, with
`TMPDIR="$HOME/.cache/opam-tmp"`:

```
python3 scripts/belt_py.py --check
dune build @belt-py/cmi @belt-py/py
```

Regenerate with `python3 scripts/belt_py.py`. Interfaces cover all eight M6
units and the SortArray helper family needed by List. `@belt-py/py` publishes
Belt_Range, its hidden Python CMJ and the compiled Stdlib/runtime alongside it.
From `_build/default/belt-py/dist`, `env -u PYTHONPATH python3 -c
'import Belt_Range as R; assert R.every(1, 5, lambda i: i > 0)'` works.
Other implementation targets are available for diagnosis, but remain outside
this alias until NAT-824 resolves [the recorded gaps](GAPS.md).

The source is the pinned `compiler/belt/dune`: ordinary Belt sources use
the checkout-built `compiler/bin/melppx.exe`, `-unsafe`, `-mel-no-check-div-by-zero`, and
`-mel-cross-module-opt`. Python disables cross-module inlining and writes
metadata exclusively to `dist/.melange-python-cmj/`. No upstream Belt build
outputs or installed JS CMIs/CMJs participate. Every compile rule uses
`(sandbox always)` so `-I dist` sees only declared CMIs, even at eight jobs.
The Stdlib inputs are exclusively `stdlib-py/dist` CMIs, Python and Python CMJs.
Implementation dependency edges carry matching Python and CMJ artifacts.

The M6 selection deliberately exposes only Id, Array, List, Option, Int, Float,
and Range through Belt. Upstream Belt is an alias-only implementation with no
mli: the generator creates matching projected ml/mli sources and keeps source
line directives. There is no upstream Belt AWK alias expansion or `-open Belt`.
The upstream cppo recipes for SortArrayInt/String are retained (`TYPE_INT` and
`TYPE_STRING`). The other cppo families (maps, sets, hash tables) belong to
excluded APIs and are not generated. No upstream source is modified.

Python preprocessing removes `[@u]` for ordinary curried callbacks. Signatures
turn JS foreign externals into value contracts, remove foreign attributes, and
remove copy's injected `mel.as 0` argument. Id's three function identity
externals also become signature values because ordinary arrows change their
primitive arity. Implementations keep those declarations and fail explicitly;
no missing operations are silently implemented. Js has only an abstract
`'a undefined` signature, used by Array's API: it defines neither values nor
runtime adapters. NAT-824 must replace this provisional type contract when it
chooses the Python undefined/option representation. Upstream licenses survive
preprocessing unchanged (some Belt files specify LGPL v3 or later; Array has
the upstream OCaml library notice). New tools and docs are MIT.

`scripts/tests/test_belt_py.py` checks deterministic generation and stale-rule
rejection, all selected signatures and clean eight-job copy/symlink builds,
then imports and exercises Range with PYTHONPATH unset. Temporary build trees
are owned and removed by pytest. The compiler bootstrap runs serially first.

Recursive `@belt-py/default` and the dist default alias build only the selected
interfaces. Blocked implementation targets stay opt-in; `@belt-py/py` builds
the runnable selection. The hidden metadata directory has an explicit empty
default alias.
