# Melange Python

An OCaml-to-Python compiler backend built on [Melange](https://melange.re/).

Melange's frontend is kept as-is through optimized Lam. A new backend then lowers Lam to a Python IR, runs tail-call and scope passes, and prints one `.py` file per OCaml module:

```
.ml / .re
  -> parse / PPX / typemod
  -> Translmod + Lambda_simplif
  -> Lam_convert + Lam passes
  -> Lam_coercion (grouped Lam)
       `-- Python: lam_compile_python -> Py IR -> TCO/scope passes -> py_dump -> .py
```

Milestone 1 compiles that program with `melpy --target python`. The driver is Melange 7.0.1-53 (OCaml 5.3) through grouped Lam. A Python IR, a keyword-scope pass, and a self-tail-call pass sit in front of the `.py` printer. The JavaScript backend is still in the tree and is not used for `--target python`.

The full Melange 7.0.1-53 source and compiler libraries are pinned under `compiler/`. See [`compiler/UPSTREAM.md`](compiler/UPSTREAM.md) for provenance and the update procedure.

## Quickstart

The compiler builds from the vendored source. Install Git, Make, opam, and Python 3.12 or newer (with virtualenv support), then create or select an OCaml **5.3.0** opam switch. CI uses OCaml 5.3.0 and Python 3.12 on GitHub-hosted Ubuntu. Run these commands from the repository root:

```sh
opam exec -- ./scripts/setup-dev.sh
opam exec -- make test
opam exec -- dune build test/hello/dist
python3 _build/default/test/hello/dist/hello.py
```

For a named local switch, use `opam exec --switch=melange-python --` in place of `opam exec --` in each command. The setup script checks OCaml and Python, installs the exact pinned opam build dependencies used by CI, and creates `.venv` with the local `melange-runtime` package and `pytest`. No externally installed `melange` package is needed. See [`compiler/UPSTREAM.md`](compiler/UPSTREAM.md) for dependency versions and source pins.

`make test` runs `dune build @runtest` for the project tests, including `tests/cram/hello.t` and `tests/printer`, followed by pytest on `runtime/python/tests` and `scripts/tests`. It uses `.venv/bin/python` after setup (otherwise `python3`). The final Quickstart command prints `hello` and exits 0. The Dune rule copies `melange_runtime` next to the artifact, so that command needs no `PYTHONPATH`. `test/run-hello.sh` is the same hello check.

Additional checks:

```sh
opam exec -- make test-upstream-smoke
opam exec -- make test-upstream
opam exec -- make check-no-js
```

`make test-upstream-smoke` runs the fast JavaScript-target `console.log` smoke check. `make test-upstream` runs the pinned upstream JavaScript blackbox suite: 132 compatible cases with 8 documented exclusions. The full suite also needs Node.js (CI uses 22.16.0), `jq`, and `tree`; see [`compiler/UPSTREAM.md`](compiler/UPSTREAM.md#upstream-javascript-blackbox-runner-nat-845) for dependencies and exclusion reasons. `make check-no-js` checks tracked JavaScript against the unchanged upstream allowlist and verifies upstream source integrity.

## Licensing

This repository uses two licenses.

- `compiler/` is GNU LGPL-2.1-or-later. It holds the vendored Melange compiler and every modification of that compiler, including the Python backend. Upstream copyright headers stay on those files. Our LGPL-2.1 text is [`compiler/LICENSE.python-backend`](compiler/LICENSE.python-backend). The upstream [`compiler/LICENSE`](compiler/LICENSE) notice is preserved. [`compiler/COPYING`](compiler/COPYING) and [`compiler/COPYING.LESSER`](compiler/COPYING.LESSER) are the GPL-3 and LGPL-3 texts shipped with Melange.
- The runtime and tooling are MIT, under the root [`LICENSE`](LICENSE). That covers `runtime/python/`, `test/`, `tests/`, `scripts/`, the root Dune files, and docs. Copyright (c) 2026 Nathan Sculli.

The directory map is in [`docs/adr/0001-repo-layout-and-licensing.md`](docs/adr/0001-repo-layout-and-licensing.md).
