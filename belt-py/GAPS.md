<!-- SPDX-License-Identifier: MIT -->
# M6 Belt runtime closure

All eleven M6 modules compile and run through `@belt-py/py`: Belt, List,
Array, Option, Int, Float, Id, Range and SortArray/SortArrayInt/SortArrayString.
The prior NAT-822 gaps are closed. Upstream sources are unchanged.

| Former gap | Python implementation and coverage |
| --- | --- |
| List mutable cons / tail assignment | Ordinary OCaml cons plus `belt.mutate_tail` updates the emitted cell's `tl` field. The current compiler uses `hd`/`tl` blocks and `0` for empty lists. List map, conversion and sort exercise mutation. |
| Array host operations | Overrides use Python list allocation, copy, append and truncation helpers. `getUndefined` returns the existing element or `caml_option.NONE` out of bounds, including negative indices. Uninitialized slots contain `NONE`. `Js.undefined` in the public interface becomes `option`; Js stays signature-only. |
| Array shuffle | `random.randrange(lo, hi)` matches upstream `Js.Math.random_int`'s half-open `[lo, hi)` interval. Empty arrays never draw. |
| Option | All APIs use the existing runtime representation: absence is `caml_option.NONE`, unit is Python `None`, nested absent options use `SomeBox`. `getUnsafe` removes exactly one Some layer (and raises Not_found on absent input, outside its contract). |
| Int / Float | Decimal prefix parsing follows upstream parseInt(s,10)/parseFloat, rejects invalid/NaN input with NONE, and never recognizes hexadecimal for Int. Integer results wrap signed 32-bit; nonfinite float-to-int returns zero. Conversions to float return actual Python floats. Number strings use decimal/exponent spelling and NaN/Infinity. |
| Id | Ordinary wrappers replace function-valued identity primitives. Comparable/Hashable functors, U variants and first-class constructors execute with ordinary callbacks. |
| SortArray family | Compiled with Array and used by List; generic stable sorting and specialized Int/String sorting are exercised. |
| Range | Runs at the default recursion limit, including 3,500 every/forEach iterations. The old everyU RecursionError was fixed by NAT-819/NAT-820. |
| Belt | Exposes all ten selected module aliases, including SortArray helpers. |

`tests/golden/belt_basic` checks reference output; `scripts/tests/test_belt_py.py`
checks representations, exact Python conversion types, shuffle bounds, Id,
and clean eight-job copy/symlink sandboxes with PYTHONPATH unset. NAT-825 ports
the larger upstream List/Array/Option suites. Other Belt families and Js APIs
remain outside M6 scope.
