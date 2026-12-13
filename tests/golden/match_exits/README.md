<!-- SPDX-License-Identifier: MIT -->

This case checks or-pattern bindings, false guards, a nested match inside
while/for loops, recursive matching, a guard containing try/with, and early
exit from a while loop that skips remaining iterations and post-loop work.
Native OCaml 5.3.0 produces the checked-in 143-byte stdout exactly.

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

The dedicated executed companion `tests/lowering/static_exits_test.ml` forces
`Lstaticcatch` **outside** `Lwhile` and `Lstaticraise` **inside** its body, both
with a plain while and with a nested while/for. It runs lowering, scope, TCO,
and printing, then executes the generated Python and checks exact stdout:

```text
catch
  while iteration < 5:
    iteration <- iteration + 1
    [for inner = 0 to 1:]  # nested fixture only
      if iteration = 3: exit 775 (iteration * 10) "payload"
      print "visit"
  print "skipped"
with 775 value payload:
  print (if value = 30 then "30" else "WRONG value")
  print payload
print (if iteration = 3 then "3" else "WRONG iteration")
```

Expected stdout has two `visit` lines (four in the nested fixture), then `30`,
`payload`, and `3`. There is no `skipped` line. Removing propagation after
`Lwhile` was tested locally: execution fails with an unexpected `skipped`
line, proving this test detects the missing cross-loop break.

Pinned Melange's `lambda_simplif.cppo.ml` only applies `Tmc.rewrite`; it does
not run OCaml's `Simplif.simplify_exits` local-exception conversion. The actual
grouped Lam of source `escape_while` therefore remains `Ltrywith` around
`Lwhile` with `Praise` inside, unlike native OCaml's simplification. The source
golden checks early-exit semantics and real pattern-generated catches/exits;
the companion explicitly enforces the cross-while static-exit boundary.
