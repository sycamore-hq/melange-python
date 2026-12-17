# Upstream source pin

## Selected sources and toolchain

- Melange: <https://github.com/melange-re/melange>, commit
  `ddc1436070616766f45e5000b7822c7156c36515` (7.0.1-53).
- Compiler libraries: <https://github.com/melange-re/melange-compiler-libs>, commit
  `7bac456ba90ad3252a9afda6cf304a06bc8baf09`.
- OCaml **5.3.0**, Dune **3.24.2**. `scripts/setup-dev.sh` is the single
  dependency installation command for local development and CI: cmdliner 2.1.2,
  cppo 1.8.0, dune-build-info 3.24.2, ppxlib 0.39.0, menhir 20260209, reason 3.18.0, merlin 5.6-503.
  The compiler and libraries are built here; an opam `melange` installation is
  neither required nor linked.

Evaluation on 2026-12-12: the planned Melange commit
`ea2bd2526965b4783d4a4980620324ac08214f1d` requires OCaml >=5.6 and <5.7.
`opam show ocaml-base-compiler --field=all-versions` listed 5.6.0~alpha1,
but no stable 5.6.0. An HTTP request for
<https://raw.githubusercontent.com/ocaml/opam-repository/master/packages/ocaml-base-compiler/ocaml-base-compiler.5.6.0/opam>
returned **404**. Thus a stable 5.6.0 switch cannot be resolved by opam locally
or by `ocaml/setup-ocaml@v3` using that repository in GitHub-hosted CI.
We did not substitute an alpha toolchain or attempt a build of the planned
commits (compiler-libs `7075eabc558f849227402d66926be2317ce63742`).
The availability gate selected the complete release fallback above, rather
than spending the two-hour issue budget on a prerelease bootstrap. The
existing `melange-python` switch was retained without changing its compiler.

## Layout and licensing

All files from the Melange archive are imported at `compiler/<upstream-path>`.
Its submodule is expanded in place at `compiler/vendor/melange-compiler-libs/`.
All files from the compiler-libs archive, including its original Dune project,
are retained. The upstream `compiler/vendor/dune` treats this source as data
and supplies the compiler-version-aware build rules, as upstream intended.

The bootstrap `compiler/core/` is now `compiler/jscomp/core/`.
`jscomp/stdlib/`, `jscomp/runtime/`, `belt/`, `ppx/`, `jscomp/test/`, and
`test/blackbox-tests/` retain their full upstream layout and contents.
`COPYING`, `COPYING.LESSER`, `LICENSE`, and all upstream file headers are
unchanged. `LICENSE.python-backend` preserves the bootstrap LGPL-2.1 text;
new Python backend files retain Nathan Sculli's LGPL-2.1-or-later headers.
Compiler-libs retains its own licensing files and OCaml linking exception.

`UPSTREAM-FILES.sha256` lists the original bytes of every imported source
file (relative to `compiler/`). `UPSTREAM-CHANGES.txt` lists every modified
upstream file. `scripts/check-upstream.py`, called by `make check-no-js`,
checks the remaining imported files against those hashes, including **all**
upstream JavaScript. `scripts/js-allowlist.txt` lists only unchanged imported
JavaScript paths. No generated JavaScript was added.

## Local changes

NAT-797 adds `py_raw.ml` / `.mli` for Python lexical containment and block
normalization. The Python IR, scope/TCO passes, lowering, and printer preserve
opaque raw expressions and relocate validated statement lines at their execution
point. Raw identifiers deliberately bypass OCaml renaming.


NAT-774 adds a Python-only check in `matching_polyfill.cppo.ml` before
constructor matching can remove switch metadata (single-constructor field
reads and two-case comparisons). It rejects `mel.as` and `mel.tag` layouts
using both constant and block constructor metadata, explicit declaration and
constructor attributes, and instantiated type expansion for parameterized
aliases. JavaScript follows the original path; `jscomp/core/lam.ml` remains unchanged. The Python lowering
also checks surviving switch metadata.

`BOOTSTRAP-PYTHON.patch` captures the exact pre-import Python backend delta
against the release pin, with core paths mapped to `jscomp/core/`. It includes
the old external-library build glue and LGPL text for historical recovery.
All Python backend source files and semantic changes were carried forward
byte-for-byte. The installed-library `gen_cmi_flags.sh` and its Dune rules are
obsolete: upstream Dune libraries expose their own in-tree interfaces.

The driver build shares one CLI library between `melpy` and `melc`; `melc`
is required by Dune's Melange extension to build the in-tree libraries.
`melc` retains the upstream JavaScript default; NAT-836 makes `melpy` default
 to Python. Both support explicit `--target python` and `--target js` flags.
The root `melange-python` package installs the private `melpy_main.exe` as
`melpy` and `melppx.exe` as `melpy-ppx` using root install stanzas; the
vendored project's `melc`, `melppx`, and `melange.*` public names remain
available exclusively to development/upstream builds. `bin/melc.ml` selects
the default from the entry point and supplies Python context to PPX calls;
`bin/melc_cli.ml` documents both defaults. `bin/dune` separates the private
Python executable from the upstream public compiler. The fixed Python `git_commit.ml` is retained instead
of upstream's generated Git metadata rule.

`compiler/dune` uses release CPPO definitions in development builds, excludes
`playground/`, marks `test/` as vendored to keep it out of recursive project
test aliases, and adds `project-libs` to
build the full Stdlib and JS runtime. `compiler/jscomp/dune` excludes the
upstream runtime tests from default traversal. These exclusions preserve the
sources while explicit upstream blackbox aliases remain available.
Project `dune build @runtest` runs hello and Cram; `make test` also runs the
Python runtime tests. `make test-upstream` runs the compatible pinned JavaScript blackbox suite;
`make test-upstream-smoke` retains the fast JS smoke check. Both smoke tests depend on the in-tree
Stdlib and JS runtime, never an installed Melange package.

### Modified upstream files

- `bin/dune`
- `bin/melc.ml`
- `bin/melc_cli.ml`
- `bin/melc_cli.mli`
- `dune`
- `jscomp/core/dune`
- `jscomp/core/js_config.ml`
- `jscomp/core/js_config.mli`
- `jscomp/core/lam_compile_main.cppo.ml`

- `jscomp/core/lam_convert.cppo.ml`: reject JavaScript null/undefined primitives
  for Python before JS undefined and OCaml None share a Lam constant (NAT-776).

### Added local files

- `BOOTSTRAP-PYTHON.patch`
- `LICENSE.python-backend`
- `UPSTREAM-CHANGES.txt`
- `UPSTREAM-FILES.sha256`
- `UPSTREAM.md`
- `bin/melc_main.ml`
- `bin/melpy_main.ml`
- `jscomp/core/git_commit.ml`
- `jscomp/core/lam_compile_python.ml`
- `jscomp/core/py.ml`
- `jscomp/core/py_dump.ml`
- `jscomp/core/py_dispatch_primitive.ml`
- `jscomp/core/raw_target.ml`
- `jscomp/core/py_pass_scope.ml`
- `jscomp/core/py_pass_tco.ml`
- `jscomp/dune`

## Upstream JavaScript blackbox runner (NAT-845)

The tested source revision is `ddc1436070616766f45e5000b7822c7156c36515`.
Run `opam exec --switch=melange-python -- make test-upstream` locally;
CI explicitly runs `opam exec -- make test-upstream`. Both call
`scripts/test-upstream.sh`. Use `make test-upstream-smoke` for the fast local
`scripts/js-smoke.sh` check. `make test` remains the project-only check.

The runner builds this checkout with `compiler/` as the Dune root in a separate
`_build/upstream/` directory. This preserves upstream `setup.sh`'s
`INSIDE_DUNE` layout without changing any upstream test or expected output.
It builds `@install` and `@runtime-export/runtime-export`, sets `MELANGE_LIB`
to the local install library directory, and exposes only the newly generated
runtime packages via `NODE_PATH` and an internal package-resolution symlink. Dune supplies the local install binaries and
libraries to Cram and its nested builds. The runner checks that the local
install `melc` resolves to `_build/upstream/default/bin/melc_main.exe`, prints
its absolute path and version, and compares explicit `--target js` output with
the JavaScript default used by the unchanged test commands.

The full unfiltered audit command from the repository root is:

```sh
opam exec --switch=melange-python -- scripts/test-upstream.sh --audit-all
```

The audit mode shares the normal runner's clean build, runtime export,
package-resolution symlink, environment exports, and JavaScript identity probe,
then runs `@@test/blackbox-tests/runtest` without exclusions. It is expected to
exit nonzero with exactly the eight documented failures below. Unknown flags
are rejected before any build.

The non-recursive `@@` alias selects all 140 compiler blackbox cases (including
directory-form `.t` cases). The normal runner uses
`python3 scripts/run-upstream-js.py --build-dir "$PWD/_build/upstream"` to
validate `scripts/upstream-js-exclusions.txt` and execute the individual Dune
alias for every non-excluded case. It prints the complete exact command and
the final pass/exclusion counts. Extra-delimiter, duplicate, malformed, stale,
and reason-free manifest entries fail the command; an empty test selection also fails. The separate js_of_ocaml playground and OCaml
unit tests are outside this JavaScript compiler blackbox suite. The runner
cleans only its separate build directory before each invocation and disables
Dune's shared cache so Cram results are executed again. Temporary files use
`_build/upstream-tmp/`, avoiding a small `/tmp` tmpfs. It prints the pass-count summary only if
every selected case succeeds; failures propagate to Make and CI.

Dependencies: the compiler toolchain above, Reason **3.18.0** (`refmt`),
Merlin **5.6-503** (`ocamlmerlin`), Node.js, `jq`, and `tree`. The same
`scripts/setup-dev.sh` installs the exact opam versions locally and in CI.
GitHub-hosted Ubuntu installs `jq` and `tree` with apt and Node **22.16.0**
with `actions/setup-node@v4`. `alcotest`, `reason-react-ppx`, and
`js_of_ocaml` are not required by this selected alias; they belong to other
upstream suites. No opam Melange package is required or used.

### Coordinator decision and verification

Coordinator Brutus approved a compatibility manifest for NAT-845 on 2026-12-12:
keep every pinned upstream test byte-unchanged, fix environment failures, and
exclude only verified upstream toolchain mismatches, with one concrete reason
per case. Every other case must execute and pass. No unexpected failure is
accepted. This preserves the approved single OCaml 5.3.0 toolchain while making
the limitations visible and auditable. The manifest is the exact exclusion
list; the following audit describes its eight entries.

On 2026-12-12 the full command executed all 140 compiler blackbox cases with
OCaml 5.3.0, Dune 3.24.2, Reason 3.18.0, Merlin 5.6-503, and Node 22.16.0.
It **failed** on these eight cases; no expectations were promoted or skipped:

- `labeled-tuples.t`: the OCaml 5.3 parser rejects labelled tuple syntax.
- `ocaml-14200.t`: the parser rejects the expected `+-` variance syntax.
- `syntactic-function-arity.t`: compiler-generated lambda identifiers differ.
- `unicode-in-regular-strings.t`: diagnostic type names have added quotes.
- `hidden-deps.t`: diagnostic source prefix and highlighted span differ.
- `flags.t`: diagnostic hint indentation and wrapping differ.
- `melange-ppx.t`: Dune prints `.melange_src/x.pp.ml` instead of `x.pp.ml`.
- `editor-stdlib-gotodef.t`: Merlin cannot locate the expected source files.

For the regression check, fresh commit archives of both recorded pins were
extracted under `_build/pristine/` (no Melange Python patches). The pristine
compiler was built with `dune build -p melange @install` and its runtime with
`dune build -p melange @runtime-export/runtime-export`, using the same switch,
Node, Merlin, temporary directory policy, and runtime lookup. Running the eight
individual `@@test/blackbox-tests/<case>` aliases with `-p melange --force`
produced **exactly the same added/deleted failure-hunk lines in all eight
cases** as the project compiler. This verifies that none of the exclusions
masks a Melange Python regression. The original upstream CI workflow
`.github/workflows/opam-build.yml` uses OCaml 5.5.0, explaining the source
syntax/snapshot mismatch with the approved 5.3 fallback.

Environment-only failures were fixed instead of excluded: `/tmp` exhaustion,
Node symlink normalization in `sys-argv.t`, and runtime module lookup in
`let-rec-lazy.t`. Both of those cases run and pass in the compatible gate.

The project tests (24 pytest cases plus Dune hello/Cram), fast JavaScript
smoke, and upstream/JavaScript source guards passed. The unfiltered audit remains failing. The compatible gate passes with
`132 passed, 8 documented OCaml-5.3/Dune-3.24 exclusions`.

## Update procedure

1. Start from a clean branch. Run the project checks and save their output.
   Archive the current `compiler/` and produce a binary-capable diff against
   archives of both recorded upstream commits. Preserve added backend files
   separately too; do not apply the historical bootstrap patch blindly.
2. Resolve the new OCaml version in the public opam repository first. Create
   a separate test switch; never replace a developer's existing switch.
   Before any opam build, run `mkdir -p "$HOME/.cache/opam-tmp"` and export
   `TMPDIR="$HOME/.cache/opam-tmp"`.
3. Download complete commit archives from
   `https://codeload.github.com/melange-re/melange/tar.gz/<sha>` and
   `https://codeload.github.com/melange-re/melange-compiler-libs/tar.gz/<sha>`.
   Import all Melange files under `compiler/`, then expand the compiler-libs
   archive under `compiler/vendor/melange-compiler-libs/`. Preserve notices.
4. Reapply and review the saved local delta, including all Python backend
   modules, CLI target selection, and build/test traversal rules. Resolve API
   changes explicitly. Keep the shared `melc` entry for building libraries.
5. Generate `UPSTREAM-FILES.sha256` from the **unmodified** archives, mapping
   compiler-libs paths into `vendor/melange-compiler-libs/`. Compare the final
   tree with both archives; update the exact modified/added lists here and
   `UPSTREAM-CHANGES.txt`. No upstream files may disappear.
6. Regenerate `scripts/js-allowlist.txt` from imported `.js`, `.mjs`, `.cjs`
   paths only after byte-comparing each with its source archive. Never add
   changed or handwritten JavaScript. Run `python3 scripts/check-upstream.py`.
7. Update the exact dependency versions in `scripts/setup-dev.sh`, OCaml in
   CI, the root package dependencies if needed, and this source record.
   Keep CI calling the same setup script as developers.
8. In the selected switch run `./scripts/setup-dev.sh`, `dune clean`,
   `make test`, `make test-upstream`, and `make check-no-js`. Confirm that
   `python3 _build/default/test/hello/dist/hello.py` prints `hello` and that
   Dune's link commands use in-tree compiler libraries. The upstream command runs the full pinned blackbox suite.
9. Inspect `git status` and `git diff --stat`. Stage the complete source
   import, including upstream dotfiles and ignored test fixtures, but no
   `_build/`, `.venv/`, or temporary build artifacts. Review and commit the
   complete pin, backend delta, toolchain, and evidence together.

## Coordinator decision after independent review (NAT-753)

**Decision:** Require a stable released OCaml compiler for the project's single
pinned toolchain across M1–M8, GitHub Actions CI, and the v0.1.0 release.
Because stable OCaml `5.6.0` is not published in opam-repository
(`ocaml-base-compiler.5.6.0/opam` returns HTTP 404) and `5.6.0~alpha1` is an
unstable pre-release (which sorts `< 5.6.0` in opam version ordering), the planned OCaml 5.6 pin is rejected as
non-reproducible/pre-release and the documented release fallback
(`OCaml 5.3.0` + Melange `7.0.1-53` commit
`ddc1436070616766f45e5000b7822c7156c36515` + `melange-compiler-libs` commit
`7bac456ba90ad3252a9afda6cf304a06bc8baf09`) is formally approved.

**Authority:** Coordinator Brutus, resolving finding 3 from the independent
codex / gpt-6.2-astra review of `8bb8d9cec0540811c5f5d68b7836af45d5067698`.
This stable-release requirement makes the toolchain selection explicit for
local development, CI, and release builds.

**Verification:** The public stable package URL above again returned HTTP 404.
`opam admin compare-versions '5.6.0~alpha1' '5.6.0'` prints
`5.6.0~alpha1 < 5.6.0`; the same command with `--lt` exits 0.
Comparing the alpha with `5.6` instead prints `5.6.0~alpha1 > 5.6`.
The alpha is rejected by the stable-only policy, not by the `>= "5.6"`
version constraint.
The approved fallback passes `make test`, `make test-upstream`, and
`make check-no-js` in the `melange-python` switch. Project Cram tests now
declare in-tree Stdlib/runtime `.cmi` and `.cmj` dependencies and pass a forced
rerun with a failing `ocamlfind` stub and `OCAMLPATH=/nonexistent`.

The JavaScript guard requires exact equality between tracked JS paths, the
allowlist, and JS paths in `UPSTREAM-FILES.sha256`; Git enumeration errors
fail the check. `scripts/tests/test_check_upstream.py`, run by `make test`,
includes regressions for deleted manifest rows for `.js`, `.mjs`, and `.cjs`,
allowlist/tracked mismatches, changed JS bytes, and Git enumeration failure.

NAT-776 adds the MIT runtime `runtime/python/melange_runtime/caml_option.py`,
list/option golden cases, and runtime/lowering/JS-rejection regression tests.

- `jscomp/core/js_implementation.cppo.ml`: for Python only, preserve the resolved
  `Stdlib.string_of_int` typed-tree origin before Lambda erases it into the same
  `String` FFI specification as unsupported `Js.String.make` (NAT-779).

- `jscomp/core/lam_compile_main.cppo.ml`: pass Lam dependency information to the
  Python emitter for deterministic cross-unit imports, retaining initialization
  dependencies even when their values are unused (NAT-784).

NAT-784 review corrections retain `Lambda.program.required_globals` before
Lambda simplification (`js_implementation.cppo.ml`) and pass them through the
optional `lam_compile_main` argument (implementation and interface), only for
Python emission. This preserves initialization for alias-only dependencies.
The JavaScript path keeps its previous dependency analysis and output.

NAT-786 changes `jscomp/core/js_implementation.cppo.ml` to choose the default
Python emission prefix with `module_name` in the input directory. Frontend
`.cmi`/`.cmt` paths and JavaScript output behavior remain unchanged. The Python
emitter uses explicit `-o` paths verbatim, including their extension. The
`--bs-module-name` option remains an npm package setting; it does not rename
OCaml units or Python files. `-c` and `-impl` retain the same naming rule.
`scripts/init-python-package.py DIRECTORY` creates a deterministic package
marker, creates missing directories, and preserves existing initializers.
Compilation-unit imports resolve siblings relative to `__package__` inside a
package and retain top-level imports for standalone scripts. Keyword and
non-identifier unit names use `importlib.import_module` with the same rule.
Runtime installation and Python metadata remain separate milestone tasks.

NAT-787 adds Python-only metadata serialization and lookup to
`jscomp/core/js_cmj_format.ml` and its interface. Python files have a separate
version header and store export names/arities and purity, without JavaScript IR.
`lam_stats_export.ml` suppresses Python closed-lambda export collection.
`lam_compile_main.cppo.ml` and its interface write the Python metadata;
`js_implementation.cppo.ml` supplies the unit name independently of `-o`.
JavaScript serialization, search paths, and inlining remain unchanged.

Python metadata format v2 binds arities/purity to a digest of the emitted Python
bytes. `js_cmj_format.ml` stages both files before atomically renaming each,
and rejects metadata whose Python output is missing or has changed. The Python
lowerer renders before the upstream compile entry publishes canonical output;
renamed output does not publish metadata for its source unit.
Python lookup stops at the first Python artifact across the output directory
and visible load paths, so sibling outputs without metadata shadow later arity
files. Staged publication applies ordinary creation permissions under the
current umask to both output files before renaming them.

NAT-790 adds a Python-only typed-tree check in
`jscomp/core/js_implementation.cppo.ml` that rejects `Tstr_recmodule` with a
located unsupported-recursive-modules diagnostic before Lambda translation and
optimization. The traversal also checks nested and unused declarations, so
optimization cannot silently remove an unsupported `module rec`. JavaScript
compilation retains its existing recursive-module behavior. The upstream-change
allowlist keeps one path entry for this file and records this additional change.

NAT-788 forwards the final public signature and typing environment from
`jscomp/core/js_implementation.cppo.ml` through optional arguments in
`jscomp/core/lam_compile_main.cppo.ml` and its `.mli` to the Python emitter.
This recovers erased aliases, expands named module types in their lexical
environment, and keeps same-spelling exception/module exports distinct after
Lam coercion. The JavaScript emission branch does not consume these arguments.

NAT-788 also changes `vendor/melange-compiler-libs/lambda/lambda.ml` so
`transl_extension_path` normalizes only the module prefix of a constructor
path. Normalizing the terminal constructor as a module incorrectly follows an
unrelated same-name alias (`Dual.M` to `B`) before constructor address lookup.
This shared frontend correction preserves ordinary paths and is checked with
native OCaml separate compilation and the pinned upstream JavaScript suite.

NAT-796 adds `melange.target` to the serialized PPX context in
`jscomp/core/cmd_ppx_apply.ml` (documented in its `.mli`), including `melc
--as-ppx`. `ppx/melange_ppx.cppo.ml` registers a pre-expansion raw target check
and exact-qualified `py.raw` expression/structure handlers;
`ppx/ast_extensions.ml` and `.mli` validate one literal string and preserve its
payload location. New `ppx/target_context.ml` resolves compiler context and the
standalone `--target` option, rejecting conflicts before expansion.

`jscomp/core/lam_convert.cppo.ml` lowers distinct `#py_raw_expr` / `#py_raw_stmt`
primitives into `Praw_python_code {code; statement}` in `lam_primitive.ml` and
`.mli`, appended to preserve the existing JS Marshal constructor tags.
`lam_analysis.ml` treats Python raw as effectful, `lam_print.ml` identifies
its target, and `lam_compile_primitive.ml` defensively rejects it on JavaScript.
`lam_compile_python.ml` rejects JS raw and gives an explicit pending-emission
diagnostic for Python raw until NAT-797.
New `jscomp/core/raw_target.ml` and integration in `js_implementation.cppo.ml`
validate preprocessed declarations and imported primitive uses before
optimization; Lambda conversion also rejects legacy JS raw before Flow parsing.
Python text never enters Flow. Existing unqualified `raw` keeps its JS meaning.

NAT-796 supports preprocessing and typing (`--mel-cmi-only`) of Python raw.
NAT-797 owns Python raw printing, lexical string/delimiter checks, indentation
and context containment from ADR 0004. Until that implementation lands, full
Python emission fails closed on `Praw_python_code`; no verbatim output bypasses
those checks. Newly authored `ppx/target_context.ml` and
`jscomp/core/raw_target.ml` carry Nathan Sculli's copyright and the project's
LGPL-2.1-or-later header, as required by ADR 0001.

NAT-796 review corrections in `bin/melc.ml` and `cmd_ppx_apply.ml`/`.mli` preserve
the incoming target when the compiler itself runs as a PPX. Explicit inner
flags must agree; errors travel as located AST error extensions. The PPX uses
composable before-expansion instrumentation for implementations and a signature
lint check (ppxlib's instrumentation API is implementation-only), leaving the
exclusive preprocessing hook free for combined drivers. Raw handlers also check
the target before parsing newly introduced syntax. `ppx/ast_extensions.ml`
normalizes decoded Python literals to an ordinary string delimiter while
retaining their source location, preventing JS interpolation of `{j|...|j}` and
`{js|...|js}` payloads. Combined-driver and nested-compiler regressions are in
`tests/cram/ppx-py-raw.t`.

NAT-796 chained-rewriter correction: `bin/melc.ml` reattaches the restored PPX
context before serializing `melc --as-ppx` output for both AST kinds, including
error ASTs. Downstream rewriters therefore retain `melange.target` and the other
PPX context cookies. Cram covers two-compiler target conflicts on `.ml`/`.mli`
and downstream generation of Python raw after an unflagged compiler rewriter.
NAT-795 passes the resolved compiler target through the serialized PPX cookie
`melange.target` in `jscomp/core/cmd_ppx_apply.ml`, for implementations,
interfaces, and `melc --as-ppx`. `bin/melc.ml` restores the inherited target
in the as-ppx bridge and diagnoses an explicit conflicting target. `ppx/melange_ppx.cppo.ml` runs target validation
before context-free JS handlers; `ppx/ast_external.ml` checks declarations
introduced during rewriting, and `ppx/ast_external_process.ml` dispatches the
Python subset to the separate `py_attributes.ml` handler. `target_context.ml`
resolves standalone flags, context, and mismatches. The common
`external_ffi_attributes.ml` recognizes Python attributes for external routing.

`jscomp/common/external_ffi_types.ml` and `.mli` append a Python wrapper to
`External_spec.t`, storing the original Python/alias attribute spellings.
Existing JS constructor numbers, payloads, and serialized bytes stay unchanged.
The wrapper travels inside the existing `mel.internal.ffi`, primitive attributes,
and `Pjs_call` through Lambda/grouped Lam without changing the JS CMJ layout.
`jscomp/core/lam_convert.cppo.ml` rejects Python-tagged calls on JS, including
eta-expanded interface externals. `lam_compile_external_call.ml` also rejects
tagged grouped Lam at the JS dispatch boundary. `lam_primitive.ml` compares
and analyzes wrapped specs without discarding provenance. Python lowering of
the new specs is implemented by the following M4 issues; M2 compatibility
authenticates Stdlib declaration identity before Lambda erasure.

`jscomp/core/js_implementation.cppo.ml` validates serialized FFI annotations in
both parsed implementations and interfaces before typing/optimization, even
without a second PPX invocation. It rejects wrong-target unused declarations before frontend erasure.

NAT-795 independent-review corrections remove erased-shape shim exemptions from
`jscomp/core/js_implementation.cppo.ml` and reject all legacy JS serialized FFI
payloads (including object creation and inline constants) before unused source
externals disappear. NAT-812 removes the temporary Stdlib primitive
authentication and rewriting now that Python compilations use their own
compiled Stdlib signatures and implementations.

`py_ffi_type_check.cppo.ml` finalizes Python primitive specifications from
resolved declaration types, including aliases and shadowed unit.
`jscomp/core/dune` builds its version-portable constant inspection. The
`builtin_ast_mapper.ml` Python path reports embedded PPX errors before fallback
unprocessed-attribute alerts inspect retained source declarations.

`ppx/melange_ppx.cppo.ml` extends the shared composable Before instrumentation
and signature lint check with Python attribute validation, leaving the single
ppxlib preprocessor slot free. JS context-free handlers also check target at
entry, protecting syntax generated by another rule. `bin/melc.ml` passes an
explicit as-ppx target into the shared context transport, which checks it
against inherited context and returns located error ASTs for both source kinds.
The Python attribute handler accepts agreeing alias specifications and rejects
contradictions. `python_identifier.ml` contains offline Unicode 15.0 XID tables
for PEP 3131 validation with strict UTF-8 decoding; regenerate them with Python
3.12 and `scripts/generate-python-identifiers.py`. No build dependency is added.
`python-tests/dune` builds a project-owned MIT composition regression driver.
New compiler modules use Nathan Sculli's LGPL-2.1-or-later notices.

NAT-795 round-2 corrections reattach outgoing PPX context in both branches of
`bin/melc.ml`'s as-ppx bridge, including embedded error ASTs. Chained rewriters
therefore retain the target cookie. The setter check stops after its second
operand and requires that immediate resolved result to be unit; getters stop
after their one receiver and may return callable attributes.

`vendor/melange-compiler-libs/typing/typedecl.ml` and `.mli` expose a default
identity external-finalization hook after type resolution and before environment
insertion/CMI publication. `jscomp/core/js_implementation.cppo.ml` installs the
Python finalizer before either source kind is typed. The hook is a no-op for JS,
introduces no compiler-library dependency on the backend, and leaves existing
JS serialized representations unchanged. The Python finalizer recomputes unit
argument erasure, unit result replacement, call versus value shape, and primitive
arity from resolved types. An internal arity attribute carries the resolved
operand count to the existing primitive parser. Finalized attributes enter both
typed declarations and their environment signatures before CMI serialization,
including inferred implementation signatures. Cram reads published CMI payloads
to compare aliases against canonical types, labelled/optional unit parameters,
and callable aliases, in addition to checking chained context and setter errors.

After rebasing NAT-795 on NAT-796, `ppx/target_context.ml` is the only PPX target
resolver and option/cookie registration. Python attributes and raw handlers use
that shared context. The inherited as-ppx transport and outgoing-context fix
from NAT-796 are retained for both AST kinds, with the interface output channel
also closed explicitly. Python-attribute preflight shares NAT-796's Before
instrumentation and signature lint hooks; generated JS-only handlers also use
the common resolver. NAT-796 raw tagging and raw target validation are preserved.

NAT-795 receiver-alias correction removes syntactic operand-count checks from
`ppx/py_attributes.ml`. Receiver shapes remain tagged in the provisional PPX
payload; the typed finalizer checks missing operands, unit receivers, and setter
operand/result requirements after expanding aliases. Whole send/get/set aliases
and setter-tail aliases therefore reach type resolution. Published-CMI probes
compare them byte-for-byte with canonical declarations in implementations and
interfaces, including mel.send. A getter's one-operand shape also remains stable
for an explicit callable result versus an aliased callable result. Invalid
missing-operand declarations and invalid setter results remain source errors.

NAT-798 adds `jscomp/core/py_compile_external_call.ml/.mli` for tagged Python
foreign operations. It collects full module paths before lowering and assigns
sorted, deduplicated aliases in the existing reserved `_mel_` namespace.
`lam_compile_python.ml` evaluates operands before foreign resolution and emits
these imports beside unit imports. Shared Lam already replaces unit returns;
optional parameters map absence to Python None and unwrap one present layer.
No imported upstream source paths change in this issue.

NAT-798 review fixes apply optional conversion to receiver and setter operands
without erasing operand units. Non-ASCII foreign module paths use importlib to
preserve exact spelling instead of Python import syntax's NFKC normalization.
Sorting and deduplication still use the original full path strings. These fixes
modify only Python backend files added by this project.

NAT-798 second review fixes extend exact Unicode spelling to foreign members
and scope components. ASCII components retain dot syntax; non-ASCII attribute
reads/writes use `caml_ffi` runtime helpers, and non-ASCII scope roots resolve
module globals then builtins with NameError for absence. `py_dump.ml` imports
this helper module only when used. These are project-owned Python backend and
runtime files; imported source paths remain unchanged.

NAT-798 third review correction replaces the explicit globals() operand with
`caml_ffi.get_global(name)`. The helper inspects the caller frame's f_globals
and f_builtins, so embedded execution can shadow globals and supply its own
builtin namespace. Generated-code and runtime regressions exercise dictionary
and module-valued __builtins__. No imported source paths change.

NAT-799 adds Python exception name/message primitives to the Python-only
primitive dispatcher. Foreign operations in the Python lowering pass preserve
CamlError, wrap Exception with the runtime-owned Py.Exn.Error ID, and leave
BaseException alone. The compiled Py library binds that canonical constructor.

NAT-799 review corrections gate the canonical constructor binding on the
internal `MELANGE_INTERNAL_PY_LIBRARY=1` build flag set by lib/py/dune, rather
than the constructor name alone. Generated modules carry a reserved origin
marker so callback recursion exhaustion can retain Stack_overflow.

NAT-799 recursion-origin review corrections use a runtime sentinel by identity,
and scan all traceback frames except the executing FFI guard itself. This
preserves callback OCaml recursion through Python stdlib helpers, without
reclassifying nested foreign recursion or a Python module's boolean marker.

NAT-799 saved-exception correction emits runtime caml_ffi guards for invocation,
attribute access/assignment, and global lookup. Generated units no longer host
foreign-operation exception guards, so reused exceptions and failed futures
cannot acquire stale compiled guard frames that impersonate callbacks.
NAT-802 completes the Python rejection inventory from ADR 0004. Pre-erasure
checks validate JS primitive declarations and imported references, reject
`mel.config` and future `mel.*` attributes, and standardize located errors.
The Python backend rejects JS-only grouped Lam operations defensively.
OCaml pattern-generated option extraction and the UID-authenticated M2 Stdlib
shim remain supported. Target guards preserve upstream JavaScript behavior.

NAT-802 review fixes authenticate JS value/type UIDs against the real runtime
signature, including identity primitives, aliases and opens. They validate
included/published signatures before CMI output and reject uncurried syntax
before expansion. Compiler-side extension checks cover late rewriters, and
serialized FFI diagnostics use the enclosing source declaration. Authenticated
Stdlib signature metadata remains transportable for existing module aliases;
this does not add callable operations to the three-entry M2 shim.

NAT-802 second-review corrections inspect `Sig_typext` arguments/results,
authenticate the actual JS runtime signature before collecting UIDs, and treat
unavailable Stdlib as a failed identity match. Declaration-location fallback
runs only on Python. A Cram regression compares JavaScript CMI bytes against
an independent reconstruction of main's unchanged generated-attribute policy
and checks dependent-interface CRC compatibility after recompilation.

NAT-802 third-review corrections use Btype's declaration iterators to cover
constrained parameters and complete class/class-type signatures. A default
no-op Typemod validation hook runs after typing and before inferred CMI/CMT
publication. Python installs the target check there; its rejection skips the
partial-CMT failure path and leaves existing artifacts untouched. JavaScript
retains the default behavior. The rebase preserves NAT-799's Py.Exn library,
runtime guards, and golden tests; a positive Py.Exn regression covers both
source kinds alongside artifact-preservation checks.

NAT-802 cyclic-type correction inspects memoized type manifests instead of
calling full head expansion, which can loop inside recursive abbreviations.
Each alias definition is visited once per check while every instantiation's
arguments are inspected. Small-stack object, polymorphic-variant and rectypes
regressions cover implementations/interfaces and JS-only payloads in cycles.
The rebase preserves NAT-797's raw-Python lowering, lexical limits and goldens.

NAT-804 adds MELANGE_PYTHON branches in jscomp/stdlib/array.cppo.ml
(array append), stdlib.cppo.ml/.mli (Math, NaN, classification, string
conversion/concatenation and console), float.cppo.ml/.mli (Math),
sys.cppo.ml (config, environment and OS type), printexc.cppo.ml (exception
fields), random.cppo.ml (entropy and private seed digest), and
camlinternalOO.cppo.ml (object allocation, excluded from M5 selection).
Every JavaScript branch retains its original text. Plain upstream Domain,
Lazy and CamlinternalLazy are unchanged; isolated Python replacements live
under stdlib-py/overrides with the original notices.

NAT-805 adds an internal Python-only inventory hook in
`jscomp/core/js_implementation.cppo.ml` immediately after Translmod and before
simplification. `MELANGE_INTERNAL_RUNTIME_PRIMS` selects its output file and
stops before code generation. New `py_runtime_inventory.ml` probes the real
Lambda conversion and Python lowering for dispatch status and target expression.

NAT-806 extends the Python-only lam_compile_python.ml and
py_dispatch_primitive.ml with byte load/store, bswap16 and string concatenation
lowering. Both checked and unsafe loads/stores use little-endian runtime helpers;
32/64-bit loads return signed values and stores retain the low bits.

NAT-806 review correction updates jscomp/core/lam_analysis.ml to retain
potentially raising checked string/bytes reads and byte allocation in Python
effect analysis, including unused let bindings. The original JavaScript purity
table is unchanged; bytes_ops regressions compare all checked read widths and
negative allocation with native OCaml 5.3.

### NAT-808: array and signed Int64 lowering

The Python-only lowerer `jscomp/core/lam_compile_python.ml` emits array
lists (including constant float arrays), checked array helpers, signed Int64
operations and boxed byte swaps. `jscomp/core/py_dispatch_primitive.ml`
dispatches array and Int32/Int64 calls; `jscomp/core/py_dump.ml` imports
the new runtime modules. Int64 constants retain exact decimal integer spelling.
Invalid unsafe array indices raise the same error as checked access, avoiding
Python negative-index wraparound; valid unsafe accesses preserve OCaml behavior.
Float-to-Int64 conversion truncates finite in-range input; unspecified
out-of-range conversions use native x86-64's minimum integer result.

The upstream file `jscomp/core/lam_constant_convert.cppo.ml` converts nativeint
literals to signed 32-bit values only for Python, preserving JavaScript behavior.

NAT-808 review follow-up: `lam_analysis.ml` retains checked array reads for
Python even when unused, because bounds failures are observable. JavaScript
classification is unchanged. The `int64_ops` golden checks unused checked
array reads and Int64 division/remainder by zero against native OCaml.

NAT-808 second-review correction keeps the array, floatarray, Int64 and Int32
Pccall families, plus caml_make_vect, conservatively effectful on Python.
This closes the caml_array_make whitelist hole and retains validation failures
in unused let bindings. Other potentially raising family calls already used
the conservative fallback. JavaScript continues through the original whitelist;
lowering tests verify both targets. Native-comparable goldens cover unused
negative allocations, invalid subranges and overlong Int64 format strings.

NAT-807 adds Python structural comparison/hash dispatch and runtime imports in
`py_dispatch_primitive.ml`, `lam_compile_python.ml`, and `py_dump.ml`. Native
NaN and functional-value semantics are covered by structural_compare.

NAT-807 review: module publication now emits an ordered runtime-field descriptor
separate from public exports, so erased aliases do not enter structural traversal.

### NAT-809: Python channel and system dispatch

The Python-only dispatcher, lowering, printer and runtime census now cover
channel I/O and system services. The census distinguishes individual Pctconst
values. Word_size/Int_size (32), Max_wosize (2147483647), and Ostype_cygwin
(false) already fold in the shared conversion. The remaining constants lower
to Python runtime queries; Backend_type is Other "Python". Runtime5 is absent
from the pinned OCaml 5.3 Lambda and Lam_compat constant types.

NAT-809 Round 1 preserves Pctconst operand evaluation before returning constants.
Channel positions and sizes check the signed 32-bit target range, raising
Sys_error/EOVERFLOW as runtime/io.c does for Max_long; LargeFile helpers retain
the exact offset. Nonblocking input uses Sys_blocked_io, text input retains
encoded byte suffixes, and closed output flush is a no-op. Sys.argv retains
one mutable array; portable signals include IO/WINCH; signaled commands return
255 as in OCaml 5.3 runtime/sys.c.

The existing lam_convert.cppo.ml upstream modification also sequences Python
operands before pre-folded word/int size, Max_wosize and Cygwin constants;
JavaScript conversion retains its existing behavior. SIGIO is preferred over
SIGPOLL on hosts where they alias, so the added -29 mapping round-trips.


NAT-812 compiles the Python prelude and bootstrap collection closure. The
Python lowerer supports lazy forcing, recursive lazy cells and computed field
writes used by tail-modulo-constructor code. The dispatcher supplies lazy and
reduced exception/backtrace primitives and uses structural min/max. Python
Stdlib field loads use ordinary compiled module imports and lazy aliases.
The obsolete primitive rewriting file is deleted. All shared-driver changes
remain gated on the Python target; the upstream JavaScript sources are unchanged.

NAT-812 Round 2 adds Python-only shutdown guarding/registration and corrects the
Python at_exit guard in the already listed Stdlib source. The preprocessed
JavaScript branch and its recorded hashes remain unchanged.

NAT-812 Round 3 replaces the Python-only at_exit closure chain/early completion
guard with an iterative stack of once-only callback slots and reentrant drain
snapshots. The existing Stdlib source entry covers this Python branch change;
the JavaScript preprocessed source and recorded branch hashes are unchanged.

NAT-812 Round 4 delegates the Python-only Stdlib callback drain/exit calls to
runtime primitives, using a private BaseException control signal and heap
snapshot stack for repeated reentrant exit. The already listed Stdlib source
and Python dispatcher entries cover these edits; the JS branch hashes and
upstream modification inventory remain unchanged.

NAT-812 Round 6 broadens the Python module-scope entry guard to Exception while
handling failures only under __main__; imported units rethrow unchanged. This
uses the already listed Python lowerer and retains module-scope exports. The
runtime no longer installs a process-wide excepthook. JS output is unchanged.

NAT-813 adds Python-only caml_random_seed_digest dispatch/imports in the already
listed Python compiler files and exposes split, state full_init and binary
serialization only under MELANGE_PYTHON in random.cppo.mli. No JavaScript branch
changes. stdlib-py/overrides/random.ml ports OCaml 5.3.0 stdlib/random.ml and
runtime/prng.c (https://github.com/ocaml/ocaml/blob/5.3.0/runtime/prng.c), preserving
the LGPL-2.1+ notices and linking exception; arrays replace Bigarray and Int64
operations implement L64X128. The private MIT Python helper hashes raw bytes.

NAT-813 Round 2 implements equivalent native environment-flag initialization with
Sys.getenv_opt in hashtbl.cppo.ml for MELANGE_PYTHON; JavaScript still selects false. The Python
Random interface adds the existing range functions and explicit 32-bit nativeint
APIs. Its override uses OCaml 5.3's Nativeint.size=32 branch through identity
conversions between identical Python int32/nativeint representations.

NAT-813 Round 3 makes mel_ast_invariant.cppo.ml accept Python nativeint literals
using Int32.of_string validation (signed decimal bounds and 32-bit nondecimal
bit patterns). Python application arguments are traversed for validation even
for unqualified function applications. JavaScript keeps its existing nativeint
suffix diagnostic and warning traversal. Existing file copyright/license headers
are preserved.

The existing Python-target AST mapper in js_implementation.cppo.ml normalizes
validated nativeint expressions and patterns to signed decimal before typing.
This prevents host-width pattern ordering from misclassifying 0xffffffffn (-1).

NAT-813 Round 4 reports nativeint normalization overflow as a located compiler
error, including literal expressions in attribute payloads skipped by the
invariant visitor. The expression/pattern source location is passed explicitly;
JavaScript continues to bypass Python nativeint normalization.

## Packaging names (NAT-836)

The root marks `compiler/` vendored so `-p melange-python` builds its local
private dependencies without installing upstream packages. Root install rules
export only `melpy`, `melpy-ppx`, and `lib/melange-python/` artifacts.
`jscomp/core/js_config.ml` resolves installed melpy libraries below that
namespace, selecting Python or JavaScript directories after CLI target selection.
The internal melc lookup remains unchanged. See ADR 0005 for the public contract.

The `compiler/dune` project-libs alias uses direct library aliases so marking
the root compiler directory vendored does not suppress its dependencies.
Callers use `@@compiler/project-libs` to select this development alias directly.

### Round-2 packaging fixes (NAT-836)

`bin/melc.ml` chooses installed `melpy-ppx` for melpy's rewriter mode and
retains internal `melppx` for melc. Only explicit target flags override caller
PPX cookies. The command default is initialized once; source-level flag
reparsing preserves the selected target. Root runtest explicitly includes the
project-owned compiler tests in the vendored workspace.

The package also installs six files below `doc/melange-python/`: README,
the MIT LICENSE, COPYING, COPYING.LESSER, LICENSE.python-backend, and the
unchanged upstream copyright notice and linking exception at `compiler/LICENSE`. This
directory is separate from upstream `doc/melange/`. Package metadata requires
Python through conf-python-3 at build time and runtime because the installed
`melpy dune-rules` command invokes `python3 -I`. It links the pinned menhirLib
directly and does not require the Menhir generator.

NAT-836 Round 3 installs `compiler/LICENSE` unchanged at
`doc/melange-python/compiler/LICENSE`, preserving the relative reference from
the installed root LICENSE. A recursive inspection of the pinned expanded
`vendor/melange-compiler-libs/` found no additional COPYING or LICENSE files
at any depth. The installed-prefix regression compares the upstream notice
bytes with the source file. No imported compiler source was changed.

## Installed Python libraries (NAT-837)

`jscomp/core/js_config.ml` and `.mli` expose the executable-relative Python
import root and identify the driver using its real executable path, including
symlinks. Internal melc retains its existing default lookup; melpy selects only
the current target's directories. `bin/melc.ml` implements the installed-root
query with missing-directory diagnostics and rejects accompanying compilation
options. `bin/melc_cli.ml` and `.mli` expose parsed defaults for that contract
and document it in CLI help. Original LGPL notices remain intact in every file.

NAT-837 Round 2 routes packaged eager imports in `jscomp/core/lam_compile_python.ml`
through `caml_module.import_unit`, also used for deferred aliases. The MIT runtime
tries the package sibling first, falling back to the absolute import root only
when ModuleNotFoundError.name matches that exact sibling. Inner dependency errors
propagate. Stdlib/Belt artifacts rebuild through their compiler dependencies.

NAT-837 Round 3 replaces lossy parsed-default comparison with an exact original
argv shape check in `bin/melc_cli.ml` / `.mli`, enforced in `bin/melc.ml` before
applying options. Only one literal --where token is a valid installed-root query;
extra flags, defaults, repeats and separators fail with Cmdliner's exit 124.
Help keeps Cmdliner precedence, version alone works, and -c remains ignored for
ordinary compilation. LGPL notices remain intact; ADR 0005 states this contract.

NAT-837 Round 4 makes shared `bin/melc_cli.ml` help select the real driver's
`--where` behavior and target default via Js_config.python_driver. melpy describes
the standalone installed Python root; internal melc describes its colon-separated
JavaScript library search path. JavaScript-only preamble/package/module-system
options are explicitly qualified. Parsing and query behavior are unchanged.
The original LGPL header remains intact; the file is uniquely listed in UPSTREAM-CHANGES.txt.
