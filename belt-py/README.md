<!-- SPDX-License-Identifier: MIT -->
# Python M6 Belt runtime

Under `opam exec --switch=melange-python --` with
`TMPDIR="$HOME/.cache/opam-tmp"`, run:

```
python3 scripts/belt_py.py --check
dune build @belt-py/default @belt-py/cmi @belt-py/py
```

`@belt-py/py` publishes all eleven M6 modules, matching interfaces and separate
Python CMJ metadata, plus Stdlib/runtime dependencies. From
`_build/default/belt-py/dist`, `env -u PYTHONPATH python3 -c 'import Belt'` works.

The source is the pinned `compiler/belt/dune`: ordinary Belt sources use
the checkout-built `compiler/bin/melppx.exe`, `-unsafe`, `-mel-no-check-div-by-zero`, and
`-mel-cross-module-opt`. Python disables cross-module inlining and writes
metadata exclusively to `dist/.melange-python-cmj/`. No upstream Belt build
outputs or installed JS CMIs/CMJs participate. Every compile rule uses
`(sandbox always)` so `-I dist` sees only declared CMIs, even at eight jobs.
The Stdlib inputs are exclusively `stdlib-py/dist` CMIs, Python and Python CMJs.
Implementation dependency edges carry matching Python and CMJ artifacts.

Belt exposes eight aliases: Id, Array, List, Option, Int, Float, Range and
SortArray. The specialized public paths are `Belt.SortArray.Int` and
`Belt.SortArray.String`; standalone `Belt_SortArrayInt` and
`Belt_SortArrayString` also import. Upstream Belt is an alias-only implementation with no
mli: the generator creates matching projected ml/mli sources and keeps source
line directives. There is no upstream Belt AWK alias expansion or `-open Belt`.
The upstream cppo recipes for SortArrayInt/String are retained (`TYPE_INT` and
`TYPE_STRING`). The other cppo families (maps, sets, hash tables) belong to
excluded APIs and are not generated. No upstream source is modified.

Python preprocessing removes `[@u]` for ordinary callbacks. Python-only
[overrides](overrides/) preserve upstream license notices and replace host
operations with MIT runtime helpers in `melange_runtime.belt`. Public Array
undefined types become options using the existing NONE sentinel, distinct from
unit. Uninitialized array slots use a private hole marker, distinct from an
explicit option None; getUndefined adds one Some layer to initialized values.
The projected interface already returns an option, so callers use Belt.Option
directly. Js.Undefined.toOption is not provided: Js remains signature-only and
Js APIs remain outside the release scope. See [the completed gap record](GAPS.md) for parsing and conversion semantics.
All compile actions retain mandatory sandboxes and the checkout-built PPX.

Tests exercise all modules with PYTHONPATH unset and clean `-j8` copy/symlink
builds. Temporary build trees are removed by pytest. `belt_basic` is a golden
case; native OCaml excludes it because it has no Melange Belt library.
