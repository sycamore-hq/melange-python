<!-- SPDX-License-Identifier: MIT -->
# Belt M6 exit tests

Run `dune test tests/belt` under the project's opam switch. The Python Mt
harness reports 189 List cases, 147 Array cases and 211 authored Option cases
(547 total). `make test` includes these through `@runtest`, together with
100,000 mutual tail calls in `tests/tco/` and the non-tail `Stack_overflow`
checks in `tests/tco/overflow/`. No runtime or compiler fix was necessary.

Each module asserts `sys.getrecursionlimit() == 1000` before and after its
cases in the same interpreter. `scripts/tests/test_belt_suites.py` checks the
exact case counts, repeats both limit checks around execution on the active
Python interpreter, and builds `@tests/belt/runtest` in fresh copy and symlink
sandboxes with PYTHONPATH unset and the Dune cache disabled. Its temporary
build trees are removed in `finally` blocks. No worktree virtualenv is needed.

Regenerate with `python3 scripts/gen_py_rules.py --mt-library --belt-library
 tests/belt` (on one line); append `--check` to reject stale generated rules.
The pytest regression exercises stale detection with the same options. All
compilation rules and the test action require `(sandbox always)`. The Belt
option declares the eleven checkout-built Belt units, Python metadata, and
interfaces and selects `%{exe:../../compiler/bin/melppx.exe}`. The upstream
pipe-first expressions are processed by this checkout PPX, never PATH melppx.

## Upstream provenance and exhaustive adaptation record

Sources are `compiler/jscomp/test/bs_list_test.ml` and `bs_array_test.ml` in
the pinned Melange tree (see `compiler/UPSTREAM.md`). Neither upstream file has
a copyright header. The port files declare `LGPL-2.1-or-later AND MIT`:
upstream declarations and cases remain LGPL-2.1-or-later; Python Mt harness
adaptations and recursion assertions are MIT. No upstream files are modified.
Line references below refer to the unchanged upstream sources.

| Source and upstream lines | Adaptation and exact reason |
| --- | --- |
| List line 11, `module J = Js.Json` | Remove unused alias. Js.Json is a JavaScript API outside M6; no test uses it. |
| List line 207, `[%debugger]` in REMOVEASSOQ | Remove JavaScript debugger statement, which has no Python equivalent or assertion. Keep every surrounding association-list case. |
| Array line 16, `let {push} = (module A)`; lines 316–318, push case | Replace module-record destructuring with qualified `A.push` at all three calls. This avoids the JS-oriented module-record destructuring mechanism while retaining the exact Belt push operations and final assertion at line 319. |
| Array lines 18–24, `'a Js.Array.t` and filter/mapi/reduce/log demo | Remove unused JS type alias and the top-level JS demo. These call Js.Array and Js.log, outside M6. The demo registers no Mt assertion; all Belt.Array assertions remain. |
| Array line 76, unused `addone` | Remove `[@u]`, retaining the function body. Python Belt uses ordinary callbacks, as documented in belt-py/README.md. |
| Both files, beginning/end | Add MIT assertions that the recursion limit is exactly 1000. Keep upstream Mt registration/helpers; resolve Mt to `tests/mt-py` rather than the JS harness. Strip trailing whitespace only. |

No registered upstream Mt cases were removed or weakened. This includes the
upstream shuffle inequality check (Array line 48, probabilistic over 3,000
elements) and List's 10,000-element reverse reductions. Original test data,
case names, pipe-first operations and assertion order remain.

## Option and remaining M6 coverage

A search of the pinned `compiler/jscomp/test/` finds no Belt.Option test.
The option-named upstream suites (`option_encoding_test.ml`,
`option_repr_test.ml`, `optional_ffi_test.ml`, `optional_regression_test.ml`)
exercise compiler option encoding or JS FFI, not Belt.Option. Therefore
`belt_option_test.ml` is an authored MIT suite. It covers all 20 operations,
including U variants, absence without callback execution, callback effects,
transforming maps, comparison callback results and exact `Not_found` from
`getExn None`. Payload probes include integers, unit, None, Some integer,
Some None and Some (Some integer), checking that extraction removes one level.
`getUnsafe` is exercised on present options only. Present `getWithDefault`
probes use distinct fallbacks, including nested None/Some and unit payloads
wrapped in options (unit itself has only one value). Every present
`mapWithDefault`/`mapWithDefaultU` probe uses a fallback distinct from its
mapped result, and every present `orElse` probe has a distinct fallback,
including competing nested `Some None` / `Some (Some 1)` values.

The remaining M6 modules have existing natural coverage:

- `tests/golden/belt_basic/main.ml`: Int/Float parsing and conversions, Id
  Comparable/Hashable functors, Range forEach/every through 3,500 iterations,
  generic SortArray stable sorting, List mutation and nested array options.
- `scripts/tests/test_belt_py.py`: Int/Float parsing edge cases, exact host
  conversion types, all Id functor/U/constructor families, Range iteration,
  generic SortArray and specialized `Belt.SortArray.Int` / `.String` sorting,
  public aliases, slot representation and shuffle bounds. Its clean parallel
  builds cover all eleven units under both sandbox modes.
- The ports here also exercise generic sorting through List.sort and the Array
  and List conversions, mutation, iteration and comparison families.
