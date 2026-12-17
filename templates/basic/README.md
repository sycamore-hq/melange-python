<!-- SPDX-License-Identifier: MIT -->

# Basic Python target project

Install `melange-python` and use its opam environment with Dune 3.21+, OCaml
5.3 and Python 3.12+. Copy this directory to your new project and run all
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
