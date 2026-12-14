<!-- SPDX-License-Identifier: MIT -->
# NAT-824 handoff: observed M6 Belt gaps

All 12 signatures (eight selected units, three SortArray helpers and the
signature-only Js type) build under `@belt-py/cmi`. This is a typechecking
bootstrap, not a claim of implemented JS operations. See README for signature
normalization. No JS null/undefined adapters or Belt runtime operations were
added by NAT-822.

The table distinguishes Python emission from runnable dependency closure.
The first errors below were observed by attempting each generated implementation
rule with the Python compiler after signature generation. A first error can
mask later errors; source externals below include all declarations, not just
the first failing one. Both generated rules and isolated probes use the
checkout-built `compiler/bin/melppx.exe`, never a host-installed PPX.
Reproduce dependency-aware builds with
`dune build belt-py/dist/Belt_List.py` (or another unit).

| Unit | CMI | Python emission / execution gap |
| --- | --- | --- |
| Belt | yes | Alias-only Python emits; deferred imports need the other seven units. Only the seven M6 aliases are exposed. |
| Belt_List | yes | First error: `not supported for --target python: mel.config` (line 61). `#makemutablelist` constructs mutable list cells; `tl [@@mel.set]` mutates tails. Depends on Array and SortArray, which are blocked. Source comments mentioning Js.null are not executable declarations. |
| Belt_Array | yes | Dune first error: `not supported for --target python: mel.set` (line 42); the isolated probe with the checkout-built PPX reports the same error. `length` setter, Array construction (`mel.new`), slice/push sends, injected `mel.as 0`; abstract Js.undefined reads/uninitialized arrays need Python representation. `Js.Math.random_int` needs replacement; the signature-only Js has no Math implementation. |
| Belt_Option | yes | Python emits and imports after callback normalization. Excluded from the initial ready alias pending NAT-824 representation coverage. getUnsafe uses `%identity`; upstream explicitly excludes None and nested absent options, so identity is valid under that restricted contract. Some unit is Python None and needs no wrapper. No compilation failure or missing runtime primitive was observed for this module. NAT-824 should verify its supported option cases before publishing it. |
| Belt_Int | yes | Dune first error: `not supported for --target python: mel.as` (line 32); the isolated probe with the checkout-built PPX reports the same error. JS isNaN, parseInt (base 10), String require replacements. `%identity` toFloat preserves a Python int rather than guaranteeing float conversion. |
| Belt_Float | yes | First error: `not supported for --target python: Pjs_call` (line 29). JS isNaN, parseFloat, String require replacements. `%identity` fromInt needs the Python float representation audit. |
| Belt_Id | yes | First error: `%identity primitive type must take a single argument ('a -> 'b)` (line 29), after callback normalization. Function identity externals need ordinary OCaml wrappers; callback/functor helpers then need runtime verification. |
| Belt_Range | yes | Python emits, imports and passes forEach/every/some/everyBy/someBy probes. Only module in @belt-py/py; no missing external declarations. forEach handles 3,000 iterations, but everyU on 3,000 values currently raises RecursionError: short-circuit recursive calls await M6 compiler TCO work (NAT-818–821). The small predicate probes pass. |
| Belt_SortArray | yes | Emits in an isolated probe; runtime needs Array, SortArrayInt and SortArrayString. Generated rule declares these Python/CMJ dependencies and thus remains blocked by Array. |
| Belt_SortArrayInt | yes | Upstream TYPE_INT cppo emits; runtime/metadata closure blocked by Array. |
| Belt_SortArrayString | yes | Upstream TYPE_STRING cppo emits; runtime/metadata closure blocked by Array. |
| Js (signature only) | yes | Abstract undefined type, no implementation, operations or Python output. Only a temporary signature dependency; Js.* remains outside release scope. |

No selected source uses executable Obj.magic, Js.Null or Js.Undefined calls;
Array's Js.undefined type and Math call are the live Js dependencies. No new
unsupported `%bs.*` declaration is introduced. The compiler may generate other
runtime calls from ordinary OCaml operations; emitted Range is exercised with
its installed runtime. This handoff does not certify every API of an emitted
but unverified module. NAT-824 must add belt_basic, representation tests (None,
Some unit, nested Some), and expand @belt-py/py to all M6 units.

## Complete external dispatch inventory

This lists first dispatch strings in ml and mli, including already supported
builtins. It is a source inventory, not a missing-runtime count. Derived using
the OCaml parser in scripts/stdlib_primitives.ml on preprocessed sources.

| Unit | Dispatch symbols |
| --- | --- |
| Belt | none |
| Belt_List | `#makemutablelist`, `tl` |
| Belt_Array | `%array_length`, `%array_unsafe_get`, `%array_unsafe_set`, `Array`, `length`, `push`, `slice` |
| Belt_Option | `%identity` |
| Belt_Int | `%addint`, `%divint`, `%identity`, `%intoffloat`, `%mulint`, `%subint`, `String`, `isNaN`, `parseInt` |
| Belt_Float | `%addfloat`, `%divfloat`, `%identity`, `%intoffloat`, `%mulfloat`, `%subfloat`, `String`, `isNaN`, `parseFloat` |
| Belt_Id | `%identity` |
| Belt_Range | none |
| Belt_SortArray | none |
| Belt_SortArrayInt | none |
| Belt_SortArrayString | none |
| Js | none |
