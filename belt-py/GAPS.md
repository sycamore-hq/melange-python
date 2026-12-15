<!-- SPDX-License-Identifier: MIT -->
# M6 Belt runtime closure

All eleven M6 modules compile and run through `@belt-py/py`: Belt, List,
Array, Option, Int, Float, Id, Range and SortArray/SortArrayInt/SortArrayString.
The prior NAT-822 gaps are closed. Upstream sources are unchanged.

| Former gap | Python implementation and coverage |
| --- | --- |
| List mutable cons / tail assignment | Opaque runtime `belt.mutable_cell` allocation prevents Lambda from folding mutated tails; `belt.mutate_tail` updates the emitted cell's `tl` field. The current compiler uses `hd`/`tl` blocks and `0` for empty lists. List map, conversion and sort exercise mutation. |
| Array host operations | Overrides use Python list allocation, copy, append and truncation helpers. `getUndefined` boxes initialized elements with `caml_option.some`, preserving explicit None and nested payloads; holes and out-of-bounds reads return `NONE`. Uninitialized slots use a private marker; ordinary array reads and structural equality/ordering/hashing expose holes as `NONE`. Shallow copies preserve the raw hole distinction for `getUndefined`. `Js.undefined` in the public interface becomes `option`; Js stays signature-only. |
| Array shuffle | `random.randrange(lo, hi)` matches upstream `Js.Math.random_int`'s half-open `[lo, hi)` interval. Empty arrays never draw. |
| Option | All APIs use the existing runtime representation: absence is `caml_option.NONE`, unit is Python `None`, nested absent options use `SomeBox`. `getUnsafe` removes exactly one Some layer (and raises Not_found on absent input, outside its contract). |
| Int / Float | Decimal prefix parsing follows upstream parseInt(s,10)/parseFloat, rejects invalid/NaN input with NONE, and never recognizes hexadecimal for Int. Integer results wrap signed 32-bit; nonfinite float-to-int returns zero. Conversions to float return actual Python floats. Number strings use decimal/exponent spelling and NaN/Infinity. |
| Id | Ordinary wrappers replace function-valued identity primitives. Comparable/Hashable functors, U variants and first-class constructors execute with ordinary callbacks. |
| SortArray family | Compiled with Array and used by List; generic stable sorting and specialized Int/String sorting are exercised. |
| Range | Runs at the default recursion limit, including 3,500 every/forEach iterations. The old everyU RecursionError was fixed by NAT-819/NAT-820. |
| Belt | Exposes eight aliases: List, Array, Option, Int, Float, Id, Range and SortArray. Specialized helpers are `Belt.SortArray.Int` / `Belt.SortArray.String`; all eleven standalone units import. |

`tests/golden/belt_basic` checks reference output; `scripts/tests/test_belt_py.py`
checks representations, exact Python conversion types, shuffle bounds, Id,
and clean eight-job copy/symlink sandboxes with PYTHONPATH unset. NAT-825 ports
the larger upstream List/Array/Option suites. Other Belt families and Js APIs
remain outside M6 scope.
