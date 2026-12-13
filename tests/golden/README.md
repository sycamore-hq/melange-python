<!-- SPDX-License-Identifier: MIT -->
# Python golden tests

Each case is a directory `tests/golden/<case>/`. Use lowercase names starting
with a letter, followed by letters, digits, underscores, or hyphens.

- `main.ml`: OCaml source compiled with the in-tree `melpy --target python`.
- `use-ppx`: optional empty marker enabling the in-tree `melppx` for FFI cases.
- `expected.stdout`: required, exact stdout bytes (including final newlines).
- `expected.stderr`: optional, exact stderr bytes; absent means empty stderr.
- `expected.exit`: optional integer process exit status; absent means `0`.
- `expected.phase`: optional `compile` for compiler diagnostic/failure cases;
  absent (or `run`) checks the generated Python process. Compilation failure
  always fails a `run` case, even if it matches the expected Python exit status.

For example, `hello/main.ml` contains `let () = print_endline "hello"` and
`hello/expected.stdout` contains `hello` followed by a newline. For a new case,
create its directory and required files, then run from the repository root:

```sh
python3 scripts/gen_golden_dune.py
opam exec --switch=melange-python -- dune test tests/golden
```

With the `melange-python` switch selected as the current switch, the test command
is also `opam exec -- dune test tests/golden`. `make test` includes these tests.
Regenerate and commit `tests/golden/dune.inc` whenever case directories change.
Dune regenerates a temporary include and compares it to the checked-in file on
`@runtest`; a stale include fails with a diff. The generator sorts cases by name
and rejects incomplete case directories.

All cases share `run_case.py` and the `golden-deps` build alias in `dune`.
Each generated rule owns a directory target `_<case>` containing compiled Python
and a complete `melange_runtime/`. It invokes `scripts/install-python-runtime.py`
with a direct `(source_tree ../../runtime/python/melange_runtime)` dependency,
so runtime edits, additions and deletions rebuild the output. The installer
copies only Python sources, excluding tests and caches, and replaces stale runtime
files without changing the generated modules or an existing `__init__.py`.
The runner explicitly removes `PYTHONPATH` before compilation and execution,
and checks generated syntax with `python3 -m py_compile`.
Library CMI/CMJ dependencies and in-tree `MELANGELIB` keep builds self-contained. Each mismatch reports the case, phase, and stream or exit
status. Unified diffs display byte strings to make trailing newlines, CRs, and
non-UTF-8 bytes visible.

The runner and generator contract tests also cover nonzero exits, stderr,
compile failures, and readable mismatch diagnostics:

```sh
python3 -m pytest -q scripts/tests/test_gen_golden_dune.py
```

These project test files and scripts are MIT licensed (see the root `LICENSE`).

For diagnostics whose paths vary, `expected.stderr.contains` selects a
required byte substring. Every byte is significant, including spaces and final
newlines. If an exact stderr file is also present, both checks must pass. Exit status and
stdout are still checked exactly. See [INT_WIDTH_DIFFS.md](INT_WIDTH_DIFFS.md)
for integer semantics and cases that intentionally differ from native OCaml.

See [the temporary M2 Stdlib prelude](../../docs/m2-stdlib-shim.md) for permitted
Stdlib uses and its removal in NAT-812. `stdlib_prelude` is byte-for-byte compared
with OCaml 5.3.0 output; its integer checks are independent of native word width.

Uncaught OCaml exceptions use exact stderr files and exit status 2. Exact comparison
rejects any Python traceback, including for `uncaught_failure` and division by zero.

The multi-feature reference programs are `calc_rpn`, `bank_records`,
`bit_tricks`, `string_builder`, `fizzbuzz`, and `collatz`. Each reference stdout
was checked byte-for-byte against native OCaml 5.3.0 and generated Python.
`bit_tricks` uses non-negative inputs up to 65535 and a 16-bit reversal;
`collatz` explores starts 1 through 100 (largest peak 9232). These cases need
no native integer-width exclusions. `string_builder` uses local declarations
of supported byte primitives, as in `strings`, until M5 supplies the modules.

The M2 list, option, exception, recursive data, closure, and deep recursion
references are `list_ops`, `option_chain`, `exn_flow`, `mutual_data`,
`closures_counter`, and `sum_10k_tail`. All six match native OCaml 5.3.0
byte-for-byte, without integer-width exclusions. They use local list/option
helpers and only the permitted M2 prelude. `sum_10k_tail` runs self-tail calls
for 10,000 and 12,000 steps with the default Python recursion limit; its largest
sum is 72,006,000, within signed 31-bit range. `mutual_data` keeps mutual
recursion bounded (depth seven), pending M6 mutual tail-call support.

## Native crosscheck

`opam exec -- make crosscheck-native` compiles cases with OCaml 5.3.0
(`ocamlopt`, falling back to `ocamlc` when unavailable) in private temporary
directories. It compares exit status and exact stdout/stderr bytes (absent
streams mean empty), and enforces `expected.stderr.contains` when supplied.
Discovery uses the same sorted, non-hidden directory rule as the Dune generator;
at least 20 cases must be present. Compilation failures always fail the check.
The shell entry point honors `TMPDIR` and removes its workspace on exit.

The explicit `scripts/native-crosscheck-exclusions.txt` manifest uses one
`case_name | reason` per line; malformed, duplicate, or stale entries fail.
Only `int_bits`, `int_divmod`, and `int_wrap` are excluded, for the intentional
32-bit versus native 63-bit integer differences in [INT_WIDTH_DIFFS.md](INT_WIDTH_DIFFS.md).
All 50 M2 cases were compiled and run: 47 matched and those three diverged.
`tail_fact`, `tail_length`, `sum_10k_tail`, and uncaught exceptions are included.

```sh
opam exec -- ./scripts/crosscheck-native.sh --audit-excluded
opam exec -- ./scripts/crosscheck-native.sh --compiler ocamlc --audit-excluded
python3 -m pytest -q scripts/tests/test_crosscheck_native.py
```

Audit mode requires each excluded case to compile successfully and diverge;
a newly matching exclusion fails so it can be removed. `--cases` and
`--exclusions` allow disposable fixture trees for runner contract tests.

Both runners reject unknown `expected.*` files and invalid phase/exit metadata.
The native crosscheck rejects `expected.phase=compile` with a case-specific
error: compiler diagnostics are target-specific and this check compares runtime
behavior only. Metadata validation covers all cases before exclusions are applied.
