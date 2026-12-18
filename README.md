<!-- SPDX-License-Identifier: MIT -->

# Melange Python

An OCaml-to-Python compiler built on [Melange](https://melange.re/).
The pinned Melange 7.0.1-53 frontend passes grouped Lam to the Python backend,
which emits one Python file per OCaml compilation unit. `melpy` defaults to
Python; `--target python` and `--target js` select a target explicitly.

See [release notes](CHANGES.md) and the [tag installation and release guide](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/release.md).

## Installation

Use **Python 3.12+**, Git, opam, and an **OCaml 5.3.0** switch.
The v0.1.0 opam package pins and installs **Dune 3.24.2**. The Dune language version
is 3.21 (`(lang dune 3.21)` in [dune-project](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/dune-project) and the
[template](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/templates/basic/dune-project)).
Ensure `python3` selects Python 3.12 or newer. The compiler is **not yet published
to the public opam-repository**. Pin and install it from Git:

If this is a new opam installation, run `opam init --bare` before creating the
switch. Existing initialized opam roots can proceed directly to switch creation.

```sh
opam switch create melange-python ocaml-base-compiler.5.3.0
eval "$(opam env --switch=melange-python --set-switch)"
opam pin add --no-action melange-python git+https://github.com/sycamore-hq/melange-python.git#v0.1.0
opam install melange-python
```

Omitting `#v0.1.0` from the pin, or cloning the default `main` branch, is for an
unreleased development checkout.

The opam dependency solver installs exactly Dune 3.24.2 and the compiler dependencies.
The vendored compiler needs no separate upstream `melange` package. See
[package names and lookup](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0005-packaging-names.md) and
[source pins](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/UPSTREAM.md).
For v0.1.0, `doc/melange-python/CHANGES.md` joins the six documentation/license
files recorded by the original ADR 0005 decision: seven installed files in
`doc/melange-python/`.

### Python runtime package

The MIT Python distribution `melange-runtime` (import name `melange_runtime`)
is **not yet published to PyPI**. To install from the `v0.1.0` source tag:

```sh
git clone --branch v0.1.0 --depth 1 https://github.com/sycamore-hq/melange-python.git
cd melange-python
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install ./runtime/python
```

Alternatively, build distributions and install either the wheel or sdist:

```sh
python3 -m pip install build
python3 -m build runtime/python
python3 -m pip install runtime/python/dist/melange_runtime-0.1.0-py3-none-any.whl
# Or: python3 -m pip install runtime/python/dist/melange_runtime-0.1.0.tar.gz
python3 -c 'import melange_runtime; print(melange_runtime.__version__)'
```

The standalone package supplies only `melange_runtime`, **not Stdlib or Belt**.
The opam installation already bundles that runtime alongside compiled Stdlib
and Belt in the import root printed by `melpy --where`.
`PYTHONPATH="$(melpy --where)"` makes all three available to generated programs,
including the template below; a separate pip install is unnecessary for that
procedure. A deployment using the standalone runtime must also provide any
compiled Stdlib/Belt modules its program imports. See the
[runtime package instructions](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/runtime/python/README.md).

## Template quickstart

Templates are kept in the Git repository, rather than the opam installation.
From a checkout, copy the template to a new directory outside the repository:

```sh
cp -R templates/basic ../my-melange-python-app
cd ../my-melange-python-app
```

Use the installed compiler's opam environment. For a relocated installation,
put its `bin` on `PATH` and `lib` on `OCAMLPATH` first. Check the committed
rules before building:

```sh
melpy dune-rules --check bin
dune build
```

Run both modules from their output directory:

```sh
(cd _build/default/bin/dist && PYTHONPATH="$(melpy --where)" python3 -m Hello)
(cd _build/default/bin/dist && PYTHONPATH="$(melpy --where)" python3 -m Ffi_sqrt)
```

Or run the files directly from the project root:

```sh
PYTHONPATH="$(melpy --where)" python3 _build/default/bin/dist/Hello.py
PYTHONPATH="$(melpy --where)" python3 _build/default/bin/dist/Ffi_sqrt.py
```

`Hello` prints `hello` followed by a newline. `Ffi_sqrt` calls `math.sqrt(2.0)`
and prints `1.4142135623730951` followed by a newline.
After adding, removing or renaming modules or changing dependencies, regenerate
and commit the rules; never edit `dune.inc` manually:

```sh
melpy dune-rules bin
```

See the [template README](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/templates/basic/README.md) and
[Dune rules reference](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/dune-rules.md).

## Language semantics

Python 3.12+ is required. See the
[semantics reference](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/semantics.md)
for 32-bit integers (`int`, `int32`, `nativeint`), floats, strings/bytes, and options.

- `int`, `int32`, and `nativeint` are signed 32-bit integers with two's-complement
  wraparound, regardless of host width. `2147483647 + 1` yields `-2147483648`.
  Integer division truncates toward zero; remainder follows the dividend's sign.
- `int64` uses signed 64-bit wraparound as specified by
  [ADR 0002's representation table](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0002-value-representation.md#scalars-and-arithmetic).
  It is implemented in v0.1.0 via `melange_runtime.caml_int64`, superseding the
  older M2 "planned for M5" note in `docs/semantics.md`.
- An OCaml string is a Python `str` in canonical UTF-8 with `surrogateescape`,
  preserving all bytes, including invalid UTF-8 and NUL, without Unicode
  normalization. Length, indexing, slicing, concatenation, comparison and hashing
  operate on encoded bytes. OCaml `bytes` uses mutable `bytearray`;
  string/bytes conversions copy.
- Option `None` is the singleton `melange_runtime.caml_option.NONE`, distinct
  from Python `None` (unit). Ordinary `Some x` erases its wrapper; sentinel or
  boxed payloads use immutable `SomeBox` depth wrappers to preserve absence at
  each nesting level. `Some ()` is Python `None`, `Some None` is `SomeBox(0)`,
  and `Some (Some None)` is `SomeBox(1)`. Extraction removes one logical `Some`
  level. Test absence with sentinel identity, never Python truthiness or
  `x is None`.

Reference: [FFI](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/ffi.md), [FFI design](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0004-python-ffi.md),
[modules](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/modules.md), [tail calls](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/tail-calls.md),
[Stdlib status](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/STDLIB_STATUS.md), and [unsupported features](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/unsupported.md).

## Development checkout

Install Git, Make, opam and Python 3.12+ with virtualenv support, and select the
OCaml 5.3.0 switch above. From the repository root:

```sh
opam exec -- ./scripts/setup-dev.sh
opam exec -- make test
opam exec -- dune build test/hello/dist
python3 _build/default/test/hello/dist/hello.py
opam exec -- make test-upstream-smoke
opam exec -- make test-upstream
opam exec -- make check-no-js
opam exec -- make check-doc-links
```

For a named switch use `opam exec --switch=melange-python --` in each command.
Setup installs pinned development dependencies and creates `.venv` with the
runtime, pytest, and build tools. `make test` runs the OCaml/Dune tests and the
runtime/tooling pytest suites. The checkout hello command prints `hello`;
its Dune rule bundles the runtime beside the output.

No handwritten JavaScript is allowed outside the unchanged vendored `compiler/`
upstream allowlist. CI enforces this with `make check-no-js`, including upstream
source integrity checks. The upstream JavaScript target remains intact:
`make test-upstream-smoke` checks a small example and `make test-upstream`
runs 132 compatible upstream cases with 8 documented exclusions. The full suite
needs Node.js (CI uses 22.16.0), `jq`, and `tree`; see
[upstream dependencies and exclusions](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/UPSTREAM.md#upstream-javascript-blackbox-runner-nat-845).
`make check-doc-links` validates repository documentation files and heading links.

## Reporting bugs

Open a [GitHub issue](https://github.com/sycamore-hq/melange-python/issues/new/choose)
using the [bug report form](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/.github/ISSUE_TEMPLATE/bug_report.yml).
Include a minimal OCaml reproducer, exact build/run commands, expected versus
actual output (including stderr), the Melange Python commit/tag and `melpy --version`,
`python3 --version`, `ocamlc -version`, `opam --version`, and `dune --version`.
Include the operating system, architecture, opam switch and relevant environment
settings. Remove secrets before submitting.

## Licensing

Licenses follow the source provenance:

- Project-authored Python backend files use **LGPL-2.1-or-later**, with the
  license text in [compiler/LICENSE.python-backend](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/LICENSE.python-backend).
  The `melange-python` opam package metadata declares `LGPL-2.1-or-later`.
- Vendored upstream Melange's **top-level notice** is
  [compiler/LICENSE](compiler/LICENSE): **LGPL-3.0-or-later** with Melange's
  additional linking permission, accompanied by [compiler/COPYING](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/COPYING)
  and [compiler/COPYING.LESSER](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/COPYING.LESSER).
  Individual vendored files and embedded subtrees under `compiler/` retain their
  own upstream notices. OCaml/INRIA compiler-core files retain **LGPL-2.1 with
  the OCaml linking exception**, for example
  [lambda_simplif.cppo.ml](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/jscomp/core/lambda_simplif.cppo.ml).
  Embedded MIT-licensed subtrees have their own
  [Flow](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/jscomp/js_parser/flow_LICENSE),
  [Sedlex](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/jscomp/js_parser/sedlex_LICENSE), and
  [pp](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/vendor/pp/LICENSE.md) license files.
  Redistributors must check per-file headers and embedded license files.
- Adapted upstream Stdlib and Belt overrides in
  [stdlib-py/overrides/](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/stdlib-py/overrides/) and
  [belt-py/overrides/](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/belt-py/overrides/) retain their upstream per-file notices:
  OCaml/INRIA LGPL-2.1 with linking exception, Melange/ReScript
  LGPL-3.0-or-later with additional linking permission, and MIT where declared
  upstream. Consult each file's header for its applicable terms.
- The Python runtime (`runtime/python/`, `melange-runtime`), [lib/py/](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/lib/py/),
  [templates/](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/templates/), tooling/scripts, documentation, and project-authored
  test code use **MIT**. See [LICENSE](LICENSE) and the standalone runtime's
  [runtime/python/LICENSE](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/runtime/python/LICENSE).
- Ported upstream test fixtures under [tests/](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/tests/) retain their upstream
  per-file license notices. For example, `LGPL-2.1-or-later AND MIT` identifies
  upstream-derived portions under LGPL and project-authored additions under
  MIT; see each file's header, including the
  [ported tail-call fixture](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/tests/tco/positions/test_simple_tailcall.ml).

The directory map is in [`docs/adr/0001-repo-layout-and-licensing.md`](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0001-repo-layout-and-licensing.md).
