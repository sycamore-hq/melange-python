<!-- SPDX-License-Identifier: MIT -->

# Release notes

## v0.1.0

Melange Python's first release delivers the M1–M8 OCaml-to-Python compiler,
Python runtime, selected libraries, packaging, and development tools.
The approved toolchain uses OCaml 5.3.0 and Python 3.12+. The v0.1.0
opam package pins and installs Dune 3.24.2. The Dune language version is
3.21 (`(lang dune 3.21)` in [dune-project](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/dune-project)).

### Compiler and values

- The pinned Melange 7.0.1-53 frontend feeds a Python backend through grouped
  Lam. `melpy` defaults to Python; `--target python` and `--target js` select
  targets explicitly. The upstream JavaScript target is preserved, with 132
  compatible upstream blackbox cases and 8 documented exclusions. See
  [source pins and upstream test scope](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/UPSTREAM.md).
- `int`, `int32`, and `nativeint` use signed 32-bit wraparound.
  `int64` uses signed 64-bit wraparound as specified by
  [ADR 0002's representation table](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0002-value-representation.md#scalars-and-arithmetic).
  It is implemented in v0.1.0 via `melange_runtime.caml_int64`, superseding the
  older M2 "planned for M5" note in `docs/semantics.md`.
  Strings use UTF-8 with `surrogateescape`, with
  operations on encoded bytes; mutable OCaml bytes use Python `bytearray`.
  Option absence uses the `NONE` sentinel, distinct from Python `None` (unit).
  Ordinary `Some` wrappers erase; nested sentinel/box payloads use `SomeBox`.
  See the [semantics reference](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/semantics.md)
  for 32-bit integers (`int`, `int32`, `nativeint`), floats, strings/bytes, and options.
- Compilation units form multi-module Python packages. Interfaces (`.mli`)
  hide implementation bindings from `__all__`. Digest-bound Python arity
  metadata in `.melange-python-cmj/` enables direct saturated cross-unit calls.
  Functors, local modules and first-class modules are supported. See
  [modules](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/modules.md) and [metadata integrity](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0003-cmj-for-python.md).
- The Python FFI supports `py.module`, `py.send`, `py.get`, `py.set`, `py.scope`,
  `[%py.raw]` expressions and `[%%py.raw]` statement blocks. `Py.Exn` exposes
  wrapped foreign exceptions. JavaScript-only FFI forms receive source
  diagnostics. See [FFI usage and limits](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/ffi.md) and
  [FFI design](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0004-python-ffi.md).

### Libraries, stack use and validation

- The selected compiled Stdlib contains 45 units backed by 104 runtime
  primitives. See [Stdlib status and API limits](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/STDLIB_STATUS.md) and
  [primitive inventory](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/runtime-prims.md). The compiled
  [Belt subset](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/belt-py/README.md) contains 11 units.
- Eligible direct self and mutual tail calls run at constant Python frame
  depth. Python's default recursion limit of 1,000 is preserved. Non-tail,
  indirect, cross-unit and protected-body calls retain the documented stack
  limits; see [tail calls](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/tail-calls.md).
- The classified upstream Melange suite baseline has 261 applicable cases,
  with 239 passing (91.57%). The baseline gate detects regressions; 18 Python
  blackbox cram tests are counted separately. These figures do not describe
  the JavaScript compatibility suite above. See the
  [test dashboard](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/test-dashboard.md) and
  [baseline gate](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/scripts/check_melange_baseline.py).

### Installation and tooling

- The `melange-python` opam package is version `0.1.0`. It installs `melpy`,
  `melpy-ppx`, compiled Python Stdlib/Belt and the runtime. `melpy --where`
  locates the installed import root after relocation.
- `melpy dune-rules [--check] DIR` generates or checks Dune rules for Python
  output. The [basic starter template](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/templates/basic/) builds `Hello`
  (prints `hello`) and `Ffi_sqrt` (prints `1.4142135623730951`). See the
  [Dune rules guide](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/dune-rules.md).
- The standalone MIT `melange-runtime` Python package is version `0.1.0` in
  [runtime/python/](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/runtime/python/). It supplies `melange_runtime` only;
  compiled Stdlib/Belt come from the opam installation.
- The [README](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/README.md) and [template guide](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/templates/basic/README.md)
  describe installation and use. A [bug report form](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/.github/ISSUE_TEMPLATE/bug_report.yml)
  captures reproduction details. CI checks documentation links and performs
  a [clean Ubuntu installation](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/.github/workflows/clean-install.yml), building
  and running both template examples on Python 3.12.

### Distribution, licensing and limitations

v0.1.0 is distributed through the GitHub source tag / Git opam pin and local
or archive Python package builds. It is **not yet published to PyPI** or the
**public opam-repository**. Follow the
[tag installation and release procedure](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/release.md).

- Project-authored Python backend files use **LGPL-2.1-or-later**, with the
  license text in [compiler/LICENSE.python-backend](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/LICENSE.python-backend).
  The `melange-python` opam package metadata declares `LGPL-2.1-or-later`.
- Vendored upstream Melange's **top-level notice** is
  [compiler/LICENSE](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/compiler/LICENSE): **LGPL-3.0-or-later** with Melange's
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
  test code use **MIT**. See [LICENSE](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/LICENSE) and the standalone runtime's
  [runtime/python/LICENSE](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/runtime/python/LICENSE).
- Ported upstream test fixtures under [tests/](https://github.com/sycamore-hq/melange-python/tree/v0.1.0/tests/) retain their upstream
  per-file license notices. For example, `LGPL-2.1-or-later AND MIT` identifies
  upstream-derived portions under LGPL and project-authored additions under
  MIT; see each file's header, including the
  [ported tail-call fixture](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/tests/tco/positions/test_simple_tailcall.ml).

See the [repository layout and licensing ADR](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/adr/0001-repo-layout-and-licensing.md)
and [README licensing summary](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/README.md#licensing).

This release supports the selected library and language subset. Recursive
modules, dynamic module imports, JavaScript-only APIs, effects, Marshal, Unix
and Str are outside its supported scope. Domains/threads and other library
stubs have specific limits. Consult [unsupported features](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/unsupported.md),
[Stdlib status](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/STDLIB_STATUS.md), [FFI limits](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/ffi.md), and
[tail-call limits](https://github.com/sycamore-hq/melange-python/blob/v0.1.0/docs/tail-calls.md) before deployment.
