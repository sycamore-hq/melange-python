<!-- SPDX-License-Identifier: MIT -->

# Basic Python target project

Install `melange-python` and use its opam environment with Dune 3.21+, OCaml
5.3.0 and Python 3.12+. From a repository checkout, copy with `cp -R templates/basic ../my-melange-python-app`,
then `cd ../my-melange-python-app`. Run all
commands below from that project's root. For a custom or relocated install,
put its `bin` on `PATH` and its `lib` on `OCAMLPATH` first.

Check the committed rules, then build both examples with one Dune command:

```sh
melpy dune-rules --check bin
dune build
```

Run the modules from the output directory:

```sh
(cd _build/default/bin/dist && PYTHONPATH="$(melpy --where)" python3 -m Hello)
(cd _build/default/bin/dist && PYTHONPATH="$(melpy --where)" python3 -m Ffi_sqrt)
```

Or run the generated files directly from the project root:

```sh
PYTHONPATH="$(melpy --where)" python3 _build/default/bin/dist/Hello.py
PYTHONPATH="$(melpy --where)" python3 _build/default/bin/dist/Ffi_sqrt.py
```

`Hello` prints `hello` followed by a newline. `Ffi_sqrt` calls Python's
`math.sqrt` on `2.0` and prints `1.4142135623730951` followed by a newline.
It uses Python's `str` through the FFI to retain that precision.

After adding, removing or renaming modules, or changing their dependencies,
regenerate and commit `bin/dune.inc`:

```sh
melpy dune-rules bin
```

Never edit `dune.inc` manually. The installed Stdlib, Belt and runtime are
loaded through `PYTHONPATH`; the output directory does not bundle them.

## Installation and reference

The compiler is not yet published to the public opam-repository. Use the
[root installation instructions](https://github.com/sycamore-hq/melange-python/blob/main/README.md#installation) to create the
OCaml 5.3.0 switch and pin/install `melange-python` from Git with Dune 3.21+.
The standalone MIT `melange-runtime` Python package can be installed from
`runtime/python/` or a built wheel/sdist; it is not yet published to PyPI.
It supplies only the runtime. The `PYTHONPATH="$(melpy --where)"` commands above
load installed Stdlib, Belt and `melange_runtime` together.

Python 3.12+ is required. `int`, `int32`, and `nativeint` use signed 32-bit
two's-complement wraparound; `int64` uses signed 64-bit wraparound. Strings are
Python `str` encoded as UTF-8 with `surrogateescape`; string operations use bytes.
OCaml `bytes` is a mutable `bytearray`, and string/bytes conversions copy.
Option `None` is the `NONE` sentinel, distinct from Python `None` (unit).
Ordinary `Some x` erases its wrapper; nested sentinel/box payloads use `SomeBox`
depth wrappers. `Some ()` is Python `None`, `Some None` is `SomeBox(0)`, and
`Some (Some None)` is `SomeBox(1)`; extraction removes one logical layer.
See [semantics](https://github.com/sycamore-hq/melange-python/blob/main/docs/semantics.md) and
[value representation](https://github.com/sycamore-hq/melange-python/blob/main/docs/adr/0002-value-representation.md).

No handwritten JavaScript is allowed outside the unchanged vendored `compiler/`
upstream allowlist; CI enforces `make check-no-js`. The upstream JavaScript
target remains intact and is tested by `make test-upstream`.

For bug reporting, use the [bug form](https://github.com/sycamore-hq/melange-python/issues/new?template=bug_report.yml)
on [GitHub Issues](https://github.com/sycamore-hq/melange-python/issues/new/choose).
Include a minimal OCaml reproducer, build/run commands, expected versus actual
output, Melange Python commit/tag and exact `melpy`, Python, OCaml, opam and Dune
versions, plus OS/environment details. See [reporting bugs](https://github.com/sycamore-hq/melange-python/blob/main/README.md#reporting-bugs).
