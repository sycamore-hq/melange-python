<!-- SPDX-License-Identifier: MIT -->

# Python modules and packages

Each OCaml compilation unit becomes one Python file. For example, `foo_bar.ml`
produces `Foo_bar.py` by default. An explicit `-o custom.py` preserves that path
exactly. Use canonical `<Unit>.py` names for units imported by other units.
The compiler driver is `melc` (`compiler/bin/melc_main.exe` in the build tree);
pass `--target python`. The repository also provides the `melpy` entry point.

## Build the three-module example

Run these commands from the repository root with the project opam switch active:

```sh
python3 scripts/gen_py_rules.py tests/packages/three_modules
python3 scripts/gen_py_rules.py tests/packages/three_modules --check
dune build @tests/packages/three_modules/py
(cd _build/default/tests/packages/three_modules/dist && env -u PYTHONPATH python3 -m Main)
```

The output is `42` followed by a newline, as recorded in
`tests/packages/three_modules/expected.stdout`. `main.ml` calls `Foo.answer`;
`foo.ml` calls `Bar.add` directly and through a functor applied to `Bar`.
`bar.mli` exposes `add` and hides the implementation's `private_add` helper.
`util.ml` is an independent unit used by the incremental build regression.

The generated `dune.inc`, included by the package's `dune` file, gives each
interface and implementation its own compilation rule. The `@py` alias builds
all outputs. Changes rebuild the affected units and their consumers; unrelated
units and the copied runtime stay unchanged. Regenerate the rules after changing
the source file set or dependencies, and commit the updated `dune.inc`.
`--check` detects stale committed rules without changing them.

## Output root and entry points

The example's built output root is
`_build/default/tests/packages/three_modules/dist/`:

```text
dist/
  __init__.py
  Main.py
  Foo.py
  Bar.py
  Util.py
  main.cmi, foo.cmi, bar.cmi, util.cmi
  .melange-python-cmj/
    main.cmj, foo.cmj, bar.cmj, util.cmj
  melange_runtime/
    __init__.py
    ...
```

The generator publishes the interfaces, Python modules, Python arity metadata,
package marker, and runtime together. The driver alone emits unit artifacts;
use the generated rules to assemble the runnable tree. Python `.cmj` files
are separate from JavaScript metadata. Canonical Python artifacts and their
matching metadata let a full cross-unit call emit `Bar.add(20, 22)` directly;
partial calls use the runtime's curried application helpers. See
[ADR 0003](adr/0003-cmj-for-python.md) for lookup and integrity rules.

Inside the output root, run `env -u PYTHONPATH python3 -m Main`. No manual search
path adjustment is necessary. The same tree is a Python package when its parent
is on Python's normal search path. Runtime imports are absolute, so package
execution also needs `melange_runtime` installed in the Python environment or
available beside the package. To demonstrate the latter, run from the repository
root:

```sh
python3 scripts/install-python-runtime.py runtime/python/melange_runtime _build/default/tests/packages/three_modules
```

Then, from `_build/default/tests/packages/three_modules`, run:

```sh
env -u PYTHONPATH python3 -m dist.Main
env -u PYTHONPATH python3 -c 'import dist.Main'
```

If the output directory is named `pkg`, the corresponding forms from its parent
are `python3 -m pkg.Main` and `import pkg.Main`. Importing the entry unit executes
its top-level OCaml initialization. Dependencies resolve within that package.

## Exports and module values

Generated units publish `__all__` with their public Python names. Interfaces
filter these exports: a `.mli`-hidden helper is absent from `__all__`, even if its
implementation remains as a private generated binding. Python keywords and
other conflicting names receive stable escaped names. OCaml callers use the
export mapping automatically.

`open`, local opens, and `include` follow OCaml scope and signature rules.
Module aliases preserve the target's identity. With `-no-alias-deps`, an erased
alias can resolve lazily on attribute access, so importing an alias wrapper need
not load the target until it is used.

Functors are callable module constructors. Constructed module values use
`types.SimpleNamespace`; a pass-through functor can retain its argument's
identity. Local modules and packed/unpacked first-class modules use the same
representation and signature-based field lookup. See
[compilation-unit imports](m3-unit-imports.md) for the detailed behavior.
Recursive modules are rejected at compile time; see
[unsupported module operations](unsupported.md).

`tests/cram/three-modules.t` checks the built entry point, native OCaml parity,
direct calls, functor application, and interface hiding.
`tests/cram/three-modules-missing-foo.t` removes `foo.ml` in a fresh copy,
regenerates its rules, and checks that compiling `main.ml` reports
`Unbound module Foo`. Both run under `make test`.

## Python foreign modules

With `melppx`, `py.module` (or `mel.module`) imports the full dotted Python
module path. Used paths are sorted lexicographically, deduplicated and assigned
reserved aliases `_mel_py_0`, `_mel_py_1`, and so on. ASCII paths use ordinary
Python imports; non-ASCII paths use `importlib.import_module` to preserve the
exact spelling without Python identifier normalization. These aliases are separate
from OCaml unit imports and source bindings. `py.scope` traverses attributes;
without a module or receiver its first component resolves in the embedding
Python globals, then that executing frame's builtins (including a custom
`__builtins__` dictionary or module), raising `NameError` if absent. Non-ASCII members
and scope components use exact string lookup through reserved runtime helpers
to avoid Python identifier normalization; ASCII components keep dot syntax.
See [ADR 0004](adr/0004-python-ffi.md) for the FFI contract.

Raw structure items (`[%%py.raw]`) execute in the generated scope at that
structure's execution point. Top-level blocks can define globals for `py.scope`
bindings. Local module blocks retain their relative suite indentation without
introducing a new Python function scope.


NAT-837 package lookup: eager unit imports and deferred module aliases use the
same runtime loader. With a package, the qualified sibling has priority. Only
when that exact sibling is absent does lookup continue with an absolute import
from the Python search path (including the installed `melpy --where` root).
An inner missing dependency in an existing sibling propagates unchanged. This
preserves user sibling shadowing without hardcoding Stdlib/Belt unit names or
checkout/install paths. As with arity metadata's first-artifact rule, deployments
must put the selected user dependencies in the package or Python import path.
