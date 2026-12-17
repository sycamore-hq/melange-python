<!-- SPDX-License-Identifier: MIT -->

# ADR 0005: Packaging names

## Status

Accepted for NAT-836, following the technical decisions' Package and release
section and the NAT-753 toolchain pin.

## Decision

| Distribution or installed name | Contract and coexistence with upstream |
| --- | --- |
| opam `melange-python` | Independent package metadata; never owns the upstream `melange` package. Compiler license: `LGPL-2.1-or-later`; original upstream notices remain intact. |
| `bin/melpy` | Python is the default target. `melpy foo.ml` emits `Foo.py`. Explicit `--target python` and `--target js` remain supported. Upstream owns `melc`, so the binaries can coexist. |
| `bin/melpy-ppx` | The installed standalone PPX; upstream owns `melppx`. Compiler target context selects Python when invoked by melpy. Standalone invocation retains upstream's JS fallback; use `--target python` for standalone Python rewriting. |
| findlib `melange-python.py` | The Py interface and implementation, below `lib/melange-python/py`. A META subpackage exposes this name. All future public libraries must use `melange-python.*`; this package never claims `melange` or `melange.*`. |
| `lib/melange-python/python` | Python Stdlib and Belt interfaces, implementations and CMJ metadata, plus the MIT `melange_runtime/` package directly inside this import root. Compiler lookup uses this directory and its `.melange-python-cmj` subdirectory. |
| `lib/melange-python/js/stdlib`, `lib/melange-python/js/runtime` | Private JavaScript compilation artifacts for `melpy --target js`, without installing upstream findlib names or writing `lib/melange/`. |
| `doc/melange-python/` | README, MIT license, three compiler license texts, and the unchanged upstream notice/linking exception at `compiler/LICENSE` (six files); separate from upstream `doc/melange/`. |
| Python distribution `melange-runtime` | Import package `melange_runtime`, MIT, Python >= 3.12; also bundled in opam under `lib/melange-python/python/melange_runtime`. The two spellings follow Python distribution/import conventions and do not claim upstream's opam or JS runtime names. |

Root `dune-project` generates the committed `melange-python.opam`. Dependencies
use the verified versions in `scripts/setup-dev.sh`. OCaml is constrained to
`>= "5.3.0" & < "5.4"`: OCaml 5.3.x, with the single approved development
and CI toolchain OCaml 5.3.0, Melange 7.0.1-53 at
`ddc1436070616766f45e5000b7822c7156c36515`, and compiler-libs at
`7bac456ba90ad3252a9afda6cf304a06bc8baf09`. No dependency on opam `melange`
is needed; all compiler libraries are built from the vendored source.
`conf-python-3` is an unconditional dependency at build time and runtime:
the installed `melpy dune-rules` command invokes `python3 -I` on every use.

## Vendored workspace

`compiler/dune-project` remains the upstream development project. Its public
`melc`, `melppx`, `melange` and `melange.*` targets support `--root compiler`
and the unchanged upstream JS tests. Internal `melc` retains its JavaScript
default and both explicit targets. These upstream names are never installed
by `dune build -p melange-python @install`.

The root marks `compiler/` as vendored so package selection can build its local
dependencies. Root `(package melange-python)` install stanzas publish the
private `melpy_main.exe` as `melpy` and the rewriter as `melpy-ppx`.
The compiler libraries remain private to the executable. `packaging.inc`
explicitly lists library artifacts to avoid installing an upstream namespace.
When adding artifacts, update this list alongside `stdlib-py/dune.inc`,
`belt-py/dune.inc`, and the runtime modules. An automated completeness check
rejects omissions, stale entries, duplicate destinations, and test/cache files.

## Verification

`scripts/tests/test_packaging.py` builds the package, checks strict opam lint,
regenerates the opam file, rejects install collisions, and installs into a
fresh prefix. It compiles and executes Python with the default and explicit
Python targets and JavaScript with the explicit JS target, using the installed
compiler and its own libraries. `tests/cram/filenames.t` compares internal
melc's JS default with explicit JS. The upstream suite checks the independent
vendored workspace. `make check-no-js` verifies unchanged upstream sources.

## Installed Python lookup (NAT-837)

`melpy --where` prints one absolute import root and a newline. It resolves the
real executable before finding `<prefix>/lib/melange-python/python`, so PATH
invocation, symlinks and moving an installed prefix all work. The query succeeds only when the original argument list contains exactly one
`--where` token and no other flags or operands. Extra tokens, including `-c`,
explicit defaults, `--target python`, repeated `--where`, and the `--` separator,
produce exit 124 and `--where must be used alone (no other flags or operands)`.
Cmdliner's help handling retains its normal precedence; standalone `--version`
also remains supported. Compatibility `-c` remains ignored in ordinary compilation. A missing root is an error, including for the development executable
in `_build`, which has no installed prefix. No checkout fallback is used.

Run generated code with `PYTHONPATH="$(melpy --where)" python3 Hello.py`.
Python compilation includes this root and its metadata subdirectory unless
`-nostdlib` is present. `MELANGELIB` replaces these defaults; explicit `-I`
directories precede them. The query reports the installed import root regardless
of `MELANGELIB`. JavaScript selects only its separate installed JS libraries.

## Installed Dune generator (NAT-839)

`melpy dune-rules [--check] DIR` reserves the first operand `dune-rules` in
melpy only. Internal `melc` retains its compiler operand handling. The command
runs the same NAT-792 generator installed as
`lib/melange-python/gen_py_rules.py`, located relative to the real executable.
Checkout callers retain their original options and byte-identical rules.
Installed rules resolve `melpy`, `melpy-ppx` and namespaced library files through
Dune; they contain no checkout or installation-prefix paths. PPX rewriting is
always enabled for installed rules so FFI modules work without extra flags.

See [the user procedure](../dune-rules.md) for project setup, installed library
lookup, execution and regeneration after source/dependency changes. Commit the
generated include and run `melpy dune-rules --check DIR` before Dune in CI.
