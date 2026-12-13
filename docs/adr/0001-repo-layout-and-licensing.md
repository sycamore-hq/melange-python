# ADR 0001: Repository layout and licensing

## Status

Accepted. Nathan Sculli decided the mixed license for this repository: `compiler/` under LGPL-2.1-or-later, and the runtime and tooling under MIT.

## Context

The repository started under the MIT License. Melange is LGPL-2.1-or-later (the identifier in its `dune-project`). Vendored Melange sources also keep their own copyright headers, which grant LGPL version 3 or any later version plus Melange's additional linking permission. Those headers cannot be replaced.

A separate `sycamore-hq/melange` repository, included as a submodule, was the other layout. This repository keeps the compiler in-tree so the Python backend changes stay in one review.

NAT-753 imports the full Melange source and its compiler-libs submodule under `compiler/`. The exact pins, toolchain evaluation, local changes, and update procedure are in [`compiler/UPSTREAM.md`](../../compiler/UPSTREAM.md).

## Decision

| Path | What it is | License |
| --- | --- | --- |
| `compiler/` | Vendored Melange compiler, Python backend modifications, and compiler build glue | LGPL-2.1-or-later |
| `compiler/LICENSE` | Unchanged upstream licensing notice | upstream text, kept |
| `compiler/LICENSE.python-backend` | GNU LGPL version 2.1 text | the license text itself |
| `compiler/COPYING` | GPL-3 text shipped with Melange | upstream text, kept |
| `compiler/COPYING.LESSER` | LGPL-3 text shipped with Melange | upstream text, kept |
| `runtime/python/` | Handwritten Python package `melange_runtime` | MIT |
| `test/` | Hello program, Dune rule, and `test/run-hello.sh` | MIT |
| `tests/` | Cram tests | MIT |
| `scripts/` | Setup, `make` helpers, and the no-JS guard | MIT |
| `docs/` | This ADR and later docs | MIT |
| `dune`, `dune-project`, `README.md` | Root tooling and project docs | MIT |
| `LICENSE` | MIT text for the runtime and tooling | MIT |

New compiler sources written here carry a copyright header for Nathan Sculli and LGPL-2.1-or-later. That includes `compiler/jscomp/core/py.ml`, `py_dump.ml`, `py_pass_scope.ml`, `py_pass_tco.ml`, `lam_compile_python.ml`, `git_commit.ml`.

Upstream copyright headers on vendored and modified Melange files stay as they were.

Issue writeups that use a different path apply to this tree as follows:

- `compiler/jscomp/core/` now matches the upstream path; the bootstrap `compiler/core/` files moved there.
- `examples/hello/` is `test/hello/`. The runtime package itself is at the issue path `runtime/python/`.

## Consequences

A binary that links the compiler with the MIT runtime is a combined work. The compiler portion stays under the LGPL. The runtime and tooling stay MIT when distributed on their own.

`make test`, `make test-upstream`, and `make check-no-js` are the local checks. `test-upstream` runs the pinned upstream JavaScript blackbox suite (132 compatible cases and 8 documented exclusions; see [`compiler/UPSTREAM.md`](../../compiler/UPSTREAM.md#upstream-javascript-blackbox-runner-nat-845)). `make test-upstream-smoke` runs the fast `console.log` check. The vendored suites remain separate from `make test`. Melange 7.0.1-53 requires OCaml 5.3, so `scripts/setup-dev.sh` and CI use that compiler rather than OCaml 5.6.

`compiler/COPYING` and `compiler/COPYING.LESSER` remain because vendored headers refer to LGPL version 3 or later, which the "or later" option of LGPL-2.1 permits.
