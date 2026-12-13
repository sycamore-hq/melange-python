<!-- SPDX-License-Identifier: MIT -->

This case checks or-pattern bindings, false guards, a nested match inside
while/for loops, recursive matching, and a guard containing try/with.
Native OCaml 5.3.0 produces the checked-in 89-byte stdout exactly.

`MELPY_DUMP_LAM=1 melpy --target python -o main.py main.ml` confirms that
optimization preserves these grouped Lam shapes (identifier stamps omitted):

```text
let either = function value ->
  catch (switch value A: exit 9 | B: exit 9 | C: "fallback")
  with 9 -> if field0(value) > 10 then "large" else "fallback"

let recursive = function n value ->
  catch (switch value A: exit 12 field0(value) field1(value)
                      B: exit 12 field1(value) field0(value) | C: 0)
  with 12 x y -> ... recursive (n - 1) ...

let loops = function value ->
  ... while ticks < 2:
        for i = 0 to 1:
          let v = opaque (...) in
          catch (switch v A: exit 18 field0(v) | B: exit 18 field1(v) | C: unit)
          with 18 a -> if a > 20 then ... else ticks <- ticks + 1
```

The direct IR tests in `tests/lowering/lowering_test.ml` additionally force
exits *across* one and two loops, an inner catch, and try/with; reused exit IDs;
recursive calls with an active catch; helper functions for loop closures;
argument exceptions; and an outer loop that must continue after its catch.
These shapes cannot reliably be forced from OCaml source, because pattern
compilation and Lam optimization can move or remove static catches.
