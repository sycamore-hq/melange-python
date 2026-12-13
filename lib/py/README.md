<!-- SPDX-License-Identifier: MIT -->

# Py

The Python-only OCaml library exposes `Py.Exn.Error`, `Py.Exn.name`, and
`Py.Exn.message`. Dune builds its interface, Python implementation, and CMJ
with `--target python`; `dune build @install` installs them as the findlib
package `melange_python.py` (the repository's current package namespace).

Add `lib/py` to `MELANGELIB` in the build tree, or the installed findlib package
directory after installation, and copy `Py.py` beside the compiled application.
Install `melange_runtime` using the normal runtime installer. The golden runner
and exception Cram tests demonstrate both steps without `PYTHONPATH`.

The Python lowering pass binds the `Py.Exn.Error` declaration to the runtime's
canonical generative ID, using the internal build flag
`MELANGE_INTERNAL_PY_LIBRARY=1` set only by this library’s implementation rule.
Ordinary user declarations, including another unit named Py, remain generative. It never allocates another ID when importing or
reloading this compilation unit.
