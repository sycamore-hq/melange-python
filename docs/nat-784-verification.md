<!-- SPDX-License-Identifier: MIT -->
# NAT-784 verification

All Dune, OCaml, make and pytest commands ran through
`TMPDIR="$HOME/.cache/opam-tmp" opam exec --switch=melange-python --` after
creating that directory. The local virtualenv uses CPython 3.14.8.

| Command | Observed result |
| --- | --- |
| `make test` | `dune build @runtest` succeeds, including all 50 M2 golden cases and the package regression; `498 passed in 16.65s` for runtime/script pytest |
| `make crosscheck-native` | `native summary: total=50, passed=47, excluded=3, failed=0, audited=0` |
| `uv run --no-project --python 3.12 --with pytest python -m pytest -q runtime/python/tests scripts/tests` | `498 passed in 17.49s` |
| `.venv/bin/pytest -q runtime/python/tests scripts/tests` | `498 passed in 17.98s` |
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
dunder_exports: Python stdout matches native OCaml 5.3.0 byte-for-byte
OCaml __name__ preserves Python entry-point and imported-module exception behavior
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

The remaining descriptor review finding is fixed in the shared `Py_ident`
allocator: all sanitized names matching `^__.*__$` are escaped with a `source`
prefix, with existing deterministic collision resolution. Native comparisons
cover `B.__dict__`, `B.__class__`, `B.__name__`, `B.__getattr__`, `B.__all__`,
escaped-name collisions, and `C.M.__dict__`, `C.M.__class__`, `C.M.__name__`,
`C.M.__repr__` on a SimpleNamespace module block. A separate generated module
with an OCaml `__name__` binding verifies that execution still uses the entry
error handler (exit 2) and imports propagate CamlError unchanged.

`dune build @tests/packages/two_modules/runtest --force` also passes and prints
all native comparison messages above, using the same TMPDIR/opam wrapper.

The signature-hidden Stdlib alias regression now compiles `b.mli` separately
(`module M : module type of Stdlib`), followed by `b.ml` (`module M = Stdlib`)
and its consumer. Generated Python and native OCaml 5.3.0 produce identical raw
stdout bytes: `42\nalias:24\ntrue\n3\nexit\nmessage\n`. This covers `print_int`,
`^`, `string_of_int`, `not`, `@`, Exit and Failure constructor matching.
The exact success message is:

```text
stdlib_interface_alias: Python stdout matches native OCaml 5.3.0 byte-for-byte
```

Runtime tests verify all supported shim mappings, curry arities and constructor
IDs, and assert that unsupported members and internal helpers raise an explicit
`AttributeError` instead of leaking through module lookup. The typed String
rewrite compares the original Stdlib value declaration UID, which survives
`module type of` interfaces; existing arbitrary String FFI rejection tests pass.
