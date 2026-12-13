<!-- SPDX-License-Identifier: MIT -->
# Compilation-unit imports

NAT-784 lowers grouped Lam `Lglobal_module` references to Python module objects,
with direct `Fld_module` accesses using the same export allocator as the defining
unit. The allocator reads the dependency's runtime signature from its `.cmi`, so
names such as `x'` and `x_prime`, or `len` and `len_`, remain distinct across units.
Lambda `Pgetglobal` becomes `Lglobal_module` before Python lowering; C calls
continue through primitive dispatch rather than naming OCaml units.

Each unit imports the union of referenced units, effectful Lam dependencies and
frontend `Lambda.program.required_globals`, deduplicated and sorted by capitalized
OCaml unit name. Required globals are captured before Lambda simplification:
otherwise an alias-only dependency can lose its initialization effects.
`Stdlib` is excluded from required-global imports and retains its M2 shim.

Ordinary units use `import B`; conflicting source exports and reserved Python
names receive a compiler-owned `_mel_unit_` alias. The existing scope pass imports
keyword paths (for example `None`) through `builtins.__import__`. Unit names with
apostrophes or other nonidentifier characters use `importlib.import_module` with
the original unit name as a string. They bind a hexadecimal-encoded alias in a
separate reserved namespace, so `B'` cannot collide with `B_prime`. One reserved
`_mel_import_module` helper import serves all such dependencies.

Static whole-module values remain Python module objects, including exported
module aliases. For nested access such as `C.M.x`, `caml_module.get` consults
the receiver's `__melange_export_names` map and reads its allocated attribute.
This matters when a signature hides siblings whose names collide after
sanitization: the actual exporting object's names must win over the restricted
signature's hypothetical allocation. Generated units publish that private map.
Coerced `Blk_module` blocks become `types.SimpleNamespace` objects through
`caml_module.make`, with their own consistent name map. Direct unit accesses
still use ordinary attributes such as `B.x` and `B.f`.

Every unit publishes `__all__` in its final Lam export-list order, including an
empty list for an empty interface. Only these identifiers participate in public
name allocation and `__melange_export_names`; retained hidden helpers and
shadowed bindings use stamp-qualified private names. Thus `.mli` hiding and
reordering cannot perturb the public names computed by separately compiled
callers. Explicit `__all__` also exports source names beginning with `_` while
excluding dependency modules and runtime imports. An OCaml `__all__` binding
receives the usual dunder escape and is listed under that escaped name.

Dynamic imports still produce an unsupported-construct diagnostic. Default
output filenames, full first-class module/functor support and
Python `.cmj` arity metadata belong to later module issues.

`tests/packages/two_modules` runs under `make test`. It checks values,
full/partial/higher-order calls, colliding sanitized exports, initialization,
exceptions, sorted dependencies and keyword/builtin/constructor name collisions.
It also compiles and executes apostrophe unit names, alias-only initialization,
signature-hidden aliases and restricted/reordered module blocks. Every fixture
compares stdout byte-for-byte with native OCaml 5.3.0 in a separate directory,
avoiding mixed compiler interface files.

Source exports whose sanitized names start and end with `__` (at least four
characters) are prefixed with `source` by the shared export allocator. This
keeps Python module and SimpleNamespace descriptors such as `__dict__` and
`__class__`, and module metadata such as `__name__`, separate from OCaml values.
The usual deterministic collision allocation also protects a literal source
binding such as `source__dict__`. Direct unit attributes, module-block fields
and nested export maps all use this same allocation.

The temporary Stdlib shim publishes the same export-name map for supported
prelude names, including `@`/`append`, `^`/`concat`, `not`/`not_` and exception
constructor IDs (`Exit` maps to `_exit_id`, preserving the cached Python API).
Module lookup checks this map rather than exposing arbitrary shim helpers;
unsupported raw names raise `AttributeError`. A separately compiled `.mli`
containing `module M : module type of Stdlib` exercises this lookup contract.
The `string_of_int` typed-tree rewrite recognizes the original declaration UID
through such signatures, keeping its distinction from arbitrary String FFI.
