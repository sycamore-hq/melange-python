<!-- SPDX-License-Identifier: MIT -->
# Compilation-unit imports

NAT-784 lowers grouped Lam `Lglobal_module` references to Python module objects,
with `Fld_module` accesses using the same export allocator as the defining unit.
The allocator reads the dependency's runtime signature from its `.cmi`, so names
such as `x'` and `x_prime`, or `len` and `len_`, remain distinct across units.
Lambda `Pgetglobal` is converted to `Lglobal_module` before Python lowering;
C calls continue through primitive dispatch, rather than naming OCaml units.

Each unit imports the union of referenced units and effectful Lam dependencies,
deduplicated and sorted by capitalized OCaml unit name. Ordinary units use
`import B`; conflicting source exports and reserved Python names receive a
compiler-owned `_mel_unit_` alias. The existing scope pass imports keyword
module paths (for example `None`) through `builtins.__import__`. Static whole
module values remain module objects, including exported module aliases.
Dynamic imports still produce an unsupported-construct diagnostic.

Stdlib retains the M2 shim and `_mel_stdlib` access procedure. Export filtering,
output filenames, first-class module construction, and Python `.cmj` arity
metadata belong to later module issues. This change does not add these features.

`tests/packages/two_modules` runs under `make test`: it checks single imports,
values, full/partial/higher-order function calls, colliding sanitized exports,
initialization, exceptions, sorted dependencies and keyword/builtin/constructor
unit-name collisions. It compares the two-module output with native OCaml in
an isolated native build directory, avoiding mixed compiler interface files.
