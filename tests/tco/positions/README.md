<!-- SPDX-License-Identifier: MIT -->
# Tail positions

Run `opam exec --switch=melange-python -- dune test tests/tco/positions`.
Regenerate with `python3 scripts/gen_py_rules.py --mt-library tests/tco/positions`.
All five modules use the Python Mt harness, with PYTHONPATH unset and the default
Python recursion limit. The pytest regressions also execute each module on the
active interpreter and rebuild in clean copy and symlink sandboxes.

The four named ports derive from `compiler/jscomp/test/` in the pinned Melange
tree (LGPL-2.1-or-later provenance; no upstream file has a copyright header).
Original declarations and cases are retained, with trailing whitespace removed.
Each port declares `LGPL-2.1-or-later AND MIT`: upstream declarations remain
LGPL-2.1-or-later and the added Python Mt harness drivers and regressions are MIT. `test_simple_tailcall.ml` aliases
the first `length` before the upstream shadowing declaration. The simple and
order files have added Mt drivers because upstream only defines functions.
The order file retains infinite upstream functions without executing them;
terminating counterparts add a fuel argument to test the same argument updates.

Coverage:

- `and_or_tailcall_test.ml`: upstream self recursion, mutual recursion through
  both Boolean right operands, and all four mutual short-circuit stop branches.
  Negative-input probes assert one observable entry per member; entering the
  recursive right operand raises immediately.
- `test_simple_tailcall.ml`: first `length` over 100,001 list cells, plus small
  checks for upstream mixed tail/non-tail `length` and `non_length`.
- `test_order_tailcall.ml`: 100,001 iterations of swaps and dependent arguments
  (`f`, `f2` through `f5`), bounded `f6`/`f7`, and deep tail plus shallow non-tail
  `f8` branches. Constants include signed 32-bit arithmetic where applicable.
- `tailcall_inline_test.ml`: original two cases and 100,000 local accumulator calls.
- `control_paths.ml`: self and mutual guarded or-pattern static exits and nested
  matches over 100,001 calls; ordinary calls inside try retain the caller's
  Failure handler at depth 100 and catch Stack_overflow at depth 100,000.
  `handler_self_deep` and `handler_mutual_deep` call recursively from the
  `with` branches for 100,000 transitions per invocation (both mutual entry
  points), with the unchanged default recursion limit.

The four eager-operand mutation regressions replace each mutual stop branch
with its recursive edge and require the corresponding Mt probe to fail.

`MELPY_DUMP_LAM` and `MELPY_DEBUG_TCO` regressions confirm static catches/raises
are actually exercised, Boolean and match mutual groups are eligible, and the
protected mutual group is rejected for non-tail calls. AST checks inspect the
resulting Python loops and ordinary calls. No compiler gap was found.
