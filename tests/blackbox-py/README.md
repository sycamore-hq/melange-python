<!-- SPDX-License-Identifier: MIT -->
# Python blackbox tests

Sixteen tests adapt the language-only portions of the pinned upstream cram
suite at repository base `81c8bfc` (the pin is recorded in `compiler/UPSTREAM.md`). Each port names its source and retains LGPL-2.1-or-later AND MIT
provenance. JavaScript logging is replaced with OCaml output functions;
code-generation snapshots are replaced with observable output assertions.

The pinned upstream contains neither `float-negative-zero-formatting.t` nor
`exception-rethrow-identity.t`. By the NAT-834 coordinator decision, those two
files are additional MIT Python regressions, not upstream ports.
`manifest.json` records the distinction (`upstream: null` for regressions).

`make test` and direct `dune build @runtest` run all tests. Each test compiles
OCaml using checkout-built `melc --target python` and `melppx`, then executes
Python with the runtime and compiled Stdlib/Belt on `PYTHONPATH`. Cram checks
output and command status. `python3` comes from PATH, independent of Make's
`PYTHON` variable; set `MELANGE_PYTHON_BIN` to explicitly select another Python.

Run `python3 scripts/run_blackbox_py.py` to force each per-file Dune alias and
write `_build/melange-suite/blackbox-results.json`. Each collection uses a fresh
run ID and disables Dune caching so interpreter changes and repeated runs
execute every cram body. A failing collection writes its JSON before returning
nonzero; CI still publishes the dashboard after test failures. Pass that file to
`scripts/suite_report.py --blackbox-results` to publish the separate results.
Durations and process diagnostics stay in JSON, so the dashboard is stable.
Blackbox results never enter the applicable suite pass-rate or test total.
