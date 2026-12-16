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

Dynamic imports still produce an unsupported-construct diagnostic.
Local and first-class modules use the same representation described below.
Python `.cmj` arity metadata belongs to a later module issue.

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

## Functors and module values (NAT-789)

Functor lowering uses the existing function and module-block representations.
A functor is a Python callable, curried through the normal application helpers;
allocations performed inside its body, such as reference cells and constructed
`SimpleNamespace` module blocks, are fresh per application. A pass-through
functor such as `module Id (X : S) = X` returns the existing argument module
value directly without copying or allocating a new module value. Full and partial
applications of two-argument functors use the same calling convention as ordinary curried functions. Generative functors
take the ordinary unit value.

Grouped Lam represents functor results and parameter/result signature coercions
with `Blk_module fields`. Each block uses `caml_module.make` to allocate a
`types.SimpleNamespace`, with an export-name map allocated from all sibling
fields. `Fld_module {name}` accesses use `caml_module.get` for parameters and
results, so the defining object's map controls keyword, apostrophe and dunder
collisions. An exact-signature compilation-unit argument remains a Python
module; the same lookup handles its export map. Signature coercion constructs
a namespace in the required signature order and excludes hidden result fields.

The grouped Lam dump for `tests/packages/functors` contains named module fields
for these cases, including nested modules and direct compilation-unit arguments.
It does not emit `Fld_na` for module access or `Blk_module_export` in a functor
body. The compilation-unit export block is consumed by grouping before Python
lowering; it is not a module value needing a positional fallback. First-class
modules are verified by NAT-790 below.

The functor package test runs through Dune `@runtest` and compares Python stdout
byte-for-byte with native OCaml 5.3.0. It covers full/partial two-argument
application, separate mutable state across repeated and generative applications,
cross-unit functors and arguments, a result exported from another unit, includes,
nested submodules, local functors, parameter/result signature coercion and
reordering, a result passed to another functor, and export-name collisions.
Runtime probes also check the namespace representation, signature hiding, and
raw-name lookup on both compilation-unit modules and functor result namespaces.

Separate-unit regressions also check pass-through functor identity and effectful
two-argument applications. The latter asserts each target's expected output
separately because OCaml leaves argument evaluation order unspecified; see
[Evaluation order](semantics.md#evaluation-order).

## Local and first-class modules (NAT-790)

`let module M = ... in`, packing `(module M : S)` and unpacking
`(val m : S)` use the functor module representation without a separate box.
Grouped Lam emits `Blk_module` for constructed/coerced module values and
`Fld_module` with the signature field name for unpacked access. Exact-signature
compilation-unit packs retain the Python module object; narrower or reordered
signatures construct a namespace. Both use the defining object's export map
through `caml_module.get`. No positional `Fld_na` fallback is needed for these
module accesses.

`tests/packages/first_class` compares stdout with native OCaml 5.3.0 for lexical
and mutable captures, fresh loop-local module state, constrained modules, local
functors, external aliases, named and anonymous packs, functor-result packs,
dynamic unpacking from lists/options/records/tuples/closures, locally abstract
types, partial calls, generative exceptions, and keyword/apostrophe/dunder names.
Runtime probes verify exact compilation-unit identity, namespace construction,
signature hiding, and reordered raw-name lookup. Recursive modules are rejected
before Lambda optimization; see [unsupported operations](unsupported.md).

NAT-788 checks `open`, `let open`, local `M.(...)`, and `include` through the
shared frontend. Included fields already appear in the final Lam exports;
Python publishes their stable names in `__all__` and `__melange_export_names`,
respecting signature filtering and later shadowing.

OCaml's final signature also contains erased (`Mp_absent`) module aliases.
Python recovers these aliases from the final public signature and allocates their
names together with runtime fields in signature order. Runtime export identifiers
are paired by signature position because coercion may rename them; matching by
spelling would conflate an exception and a module with the same name.

Required globals still import eagerly. Erased aliases whose targets are absent
from required globals resolve only on attribute access, using a PEP 562 module
`__getattr__` and caching the result in module globals. This lets `-no-alias-deps`
wrapper units import without their targets' Python implementations or side
effects. Lazy imports use the same sibling-first, absolute-fallback loader rule as eager imports
and retain Python's canonical module identity. Unknown names raise
`AttributeError`; failed target imports are not cached.

Materialized nested modules use a `SimpleNamespace` subclass with the same lazy
alias behavior. Final-signature completion recovers their erased aliases and
updates export-name allocation when aliases introduce collisions. Named module
types are expanded in the final typing environment, extended with each nested
signature. Alias resolvers capture their lexical module objects. A restricted
signature builds a fresh view and leaves the shared source module untouched.
Already published objects with matching signatures retain their identity without
forcing lazy aliases. Hidden aliases stay outside public exports; empty units
still publish empty export metadata.

Constructor address lookup normalizes only the enclosing module path, keeping
an exception separate from a same-spelling module alias. Public runtime lookup
maps prefer the constructor when an erased alias shares its spelling; the alias
still has its own allocated Python attribute. This also covers nested modules
and signatures where the alias precedes the exception.

`tests/packages/open_include` compares stdout byte-for-byte with native OCaml
5.3.0 and checks direct Python calls, star imports, alias-only files, transitive
and constrained aliases, nested paths, sanitized-name collisions, initialization,
and filtered/shadowed includes under `@runtest`.

Signature completion traverses alias-free destination signatures too: hiding the
last alias still requires a view, including within nested modules. The package
regressions run with `PYTHONPATH` unset and use the Dune-installed runtime copied
into each output root by `scripts/install-python-runtime.py`.

One export-completion pass memoizes views by raw module identity and normalized
public signature, including alias target paths and nested signatures. The memo
retains each raw object until completion finishes, so its identity cannot be
reused during the pass. Same-unit pass-through exports share one completed view;
a different constraint still gets an isolated view without modifying the source.

Publication enriches an unsealed local module in place only for an additive
completion that keeps every existing field and child identity. It seals the
result with its normalized signature, preserving first-class values captured
before publication. Completion plans all public views first, so an earlier
narrow export cannot claim the shared raw object. Narrowing, renaming, and
constraints on sealed modules use isolated views; exact sealed signatures reuse
the published object.
