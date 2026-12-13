<!-- SPDX-License-Identifier: MIT -->
# NAT-784 verification

All Dune, OCaml, make and pytest commands ran through
`TMPDIR="$HOME/.cache/opam-tmp" opam exec --switch=melange-python --` after
creating that directory. The local virtualenv uses CPython 3.14.8.

| Command | Observed result |
| --- | --- |
| `make test` | `dune build @runtest` succeeds, including all 50 M2 golden cases and the package regression; `494 passed in 16.47s` for runtime/script pytest |
| `make crosscheck-native` | `native summary: total=50, passed=47, excluded=3, failed=0, audited=0` |
| `uv run --no-project --python 3.12 --with pytest python -m pytest -q runtime/python/tests scripts/tests` | `494 passed in 16.86s` |
| `.venv/bin/pytest -q runtime/python/tests scripts/tests` | `494 passed in 17.24s` |
| `make test-upstream-smoke` | `js smoke: ok` |
| `make check-no-js` | `check-upstream: ok (2948 unchanged imported files)` and `check-no-js: ok` |
| `git diff --check` | No output; exit 0 |

The `make test` package rule compiles `b.ml` to `B.py`, `a.ml` to `A.py`,
checks that `A.py` imports `B` once and accesses `B.f` and `B.x`, then compares
Python stdout byte-for-byte with the fixture and with native OCaml 5.3.0.
Its exact success messages are:

```text
two_modules: Python output matches native OCaml 5.3.0
unit keyword, builtin, constructor collisions and sorted imports passed
```

The shared native crosscheck's three exclusions are the existing intentional
integer-width differences; the module fixture uses width-independent values.
