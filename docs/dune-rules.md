<!-- SPDX-License-Identifier: MIT -->

# Build a Python package with Dune

Install `melange-python`, then run these commands in the same opam environment.
The installed generator needs Python 3 and `ocamldep` from the compiler's OCaml
5.3 toolchain. It scans one directory for `.ml` and optional `.mli` files;
source stems must be OCaml identifiers, and every interface needs an implementation.

Create `dune-project` at your project root:

```lisp
(lang dune 3.21)
(using directory-targets 0.1)
```

Put your modules in `bin/` (or another directory). Generate its rules:

```sh
melpy dune-rules bin
```

Create `bin/dune`:

```lisp
(include dune.inc)
```

Build and run a module named `main.ml`:

```sh
dune build
(cd _build/default/bin/dist && PYTHONPATH="$(melpy --where)" python3 -m Main)
```

Plain `dune build` uses Dune's implicit default alias (`@all`), building the
Python outputs alongside existing targets such as native executables. The
include does not override that alias. To build only the generated Python
outputs, use `dune build @bin/py` for this layout, or `dune build @py` when
the generated include is at the project root.

Local units share a flat Python import namespace with installed libraries.
Names in a `melpy dune-rules` directory must not collide, case-insensitively,
with installed Stdlib/Belt/runtime modules or packages (for example `Array`,
`List`, `Stdlib`, `Belt`, or `melange_runtime`). This restriction applies to
unused modules and `.mli` files too. Both generation and `--check` reject all
conflicting files with a rename diagnostic, preserving any existing include.
Rename the local units and update their references, then regenerate the rules.
Reserved names come from the actual installed Python modules/packages and
OCaml interfaces, so relocation does not change the check. Checkout generator
callers retain their existing behavior.

The output directory contains your modules, interfaces, CMJ metadata and
`__init__.py`. Stdlib, Belt and `melange_runtime` load from the installed import
root on `PYTHONPATH`; the output tree does not bundle them. The rules use installed
`melpy` and `melpy-ppx`, including for `[@@mel.module "math"]` FFI attributes.
Dependency ordering comes from `ocamldep -modules`; cycles are rejected.
Each compilation uses a private directory and declares its dependencies for
Dune sandboxing. Installed dependency discovery and generated compile actions
share the same sanitized compiler environment, ignoring ambient `MELANGELIB`
so undeclared external interfaces cannot change incremental builds. They also
clear `OCAMLLIB`, `CAMLLIB`, `OCAMLPARAM`, `BUILD_PATH_PREFIX_MAP`,
`OCAML_BINANNOT_WITHENV`, `MELANGE_INTERNAL_RUNTIME_PRIMS` and
`MELANGE_INTERNAL_PY_LIBRARY`, which can affect include expansion, parsing,
metadata or internal code generation. The compiler target is explicitly Python
and is passed to the PPX through its context; no target environment override is
read. `MELPY_DUMP_LAM`, `MELPY_DEBUG_TCO`, `TERM`, `CLICOLOR`, `CLICOLOR_FORCE`,
`OCAML_COLOR`, `OCAML_ERROR_STYLE` and
`OCAMLTOP_UTF_8` only affect diagnostics. The vendored configuration also has an
`OCAML_FLEXLINK` Windows-linker override; these compilation actions do not link.
Temporary-directory and OCaml runtime settings retain
their normal behavior. `PATH` and `OCAMLPATH` resolve the tools and libraries
tracked by Dune's installed-file dependencies. Direct `melpy` invocation retains
its documented `MELANGELIB` override; checkout generator rules are unchanged.
The installed generator runs with `python3 -I`, ignoring `PYTHONPATH`,
`PYTHONHOME`, user site packages and imports from the current directory so local
files cannot shadow its Python standard-library modules.

For a custom or relocated prefix, put its `bin` directory on `PATH` and its
`lib` directory on `OCAMLPATH` before building. Generated rules use Dune's
`%{bin:...}` and `%{lib:melange-python:...}` references, so moving the install
does not embed the previous prefix or require regenerating rules.

After adding, removing or renaming a module, adding/removing an interface, or
changing dependencies between modules, run `melpy dune-rules bin` again and
commit the updated `bin/dune.inc`. Ordinary implementation edits that preserve
dependencies do not require regeneration. Never edit `dune.inc` manually.

Check the committed rules in CI before building:

```sh
melpy dune-rules --check bin
dune build
```

`--check` exits nonzero for missing, edited or outdated rules and prints the
exact `melpy dune-rules` repair command. The check reads the sources directly;
run it before Dune so a stale include cannot prevent Dune from loading the
project. For a package path starting with `-`, use `melpy dune-rules -- DIR`.

`dune-rules` is reserved only as melpy's first argument. `melc dune-rules`
retains the upstream compiler's unknown-input error. Explicit `-impl dune-rules`
can still select an unusually named source file. All existing compiler flags
remain available outside this subcommand.
