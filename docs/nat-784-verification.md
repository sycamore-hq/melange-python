<!-- SPDX-License-Identifier: MIT -->
# NAT-784 verification

All Dune, OCaml, make and pytest commands ran through
`TMPDIR="$HOME/.cache/opam-tmp" opam exec --switch=melange-python --` after
creating that directory. The local virtualenv uses CPython 3.14.8.

| Command | Observed result |
| --- | --- |
| `make test` | `dune build @runtest` succeeds, including all 50 M2 golden cases and the package regression; `496 passed in 17.54s` for runtime/script pytest |
| `make crosscheck-native` | `native summary: total=50, passed=47, excluded=3, failed=0, audited=0` |
| `uv run --no-project --python 3.12 --with pytest python -m pytest -q runtime/python/tests scripts/tests` | `496 passed in 17.36s` |
| `.venv/bin/pytest -q runtime/python/tests scripts/tests` | `496 passed in 17.86s` |
| `make test-upstream-smoke` | `js smoke: ok` |
| `make check-no-js` | `check-upstream: ok (2947 unchanged imported files)` and `check-no-js: ok` |
| `git diff --check` | No output; exit 0 |

The `make test` package rule compiles `b.ml` to `B.py`, `a.ml` to `A.py`,
checks that `A.py` imports `B` once and accesses `B.f` and `B.x`, then compares
Python stdout byte-for-byte with the fixture and with native OCaml 5.3.0.
Its exact success messages are:

```text
two_modules: Python output matches native OCaml 5.3.0
unit keyword, builtin, constructor collisions and sorted imports passed
apostrophe: Python stdout matches native OCaml 5.3.0 byte-for-byte
alias_initialization: Python stdout matches native OCaml 5.3.0 byte-for-byte
nested_alias: Python stdout matches native OCaml 5.3.0 byte-for-byte
nested_collision: Python stdout matches native OCaml 5.3.0 byte-for-byte
```

The shared native crosscheck's three exclusions are the existing intentional
integer-width differences; the module fixture uses width-independent values.

Independent review of the initial head requested three corrections. These
regressions now pass in the same Dune package rule:

- `b'.ml` imported by string prints exactly `24` (without a newline), with two
  apostrophe units sharing one helper import and a `B_prime` unit present.
- An alias-only dependency prints exactly `B\nA\n`, with one `import B`.
- `C.M.x` behind a signature prints exactly `42` (without a newline).
- Restricted/reordered signatures with `x'` / `x_prime` siblings and a local
  module alias print exactly `42\n24\n42`.

Every comparison uses raw stdout bytes from generated Python and native OCaml
5.3.0, with separately compiled `.cmi` files. Module-block runtime tests also
check that nested module objects keep their identity and values.
