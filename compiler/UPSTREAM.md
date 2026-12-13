# Upstream source pin

## Selected sources and toolchain

- Melange: <https://github.com/melange-re/melange>, commit
  `ddc1436070616766f45e5000b7822c7156c36515` (7.0.1-53).
- Compiler libraries: <https://github.com/melange-re/melange-compiler-libs>, commit
  `7bac456ba90ad3252a9afda6cf304a06bc8baf09`.
- OCaml **5.3.0**, Dune **3.24.2**. `scripts/setup-dev.sh` is the single
  dependency installation command for local development and CI: cmdliner 2.1.2,
  cppo 1.8.0, dune-build-info 3.24.2, ppxlib 0.39.0, menhir 20260209.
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

`BOOTSTRAP-PYTHON.patch` captures the exact pre-import Python backend delta
against the release pin, with core paths mapped to `jscomp/core/`. It includes
the old external-library build glue and LGPL text for historical recovery.
All Python backend source files and semantic changes were carried forward
byte-for-byte. The installed-library `gen_cmi_flags.sh` and its Dune rules are
obsolete: upstream Dune libraries expose their own in-tree interfaces.

The driver build shares one CLI library between `melpy` and `melc`; `melc`
is required by Dune's Melange extension to build the in-tree libraries.
Both retain the upstream JavaScript default and explicit `--target python`
and `--target js` flags. The fixed Python `git_commit.ml` is retained instead
of upstream's generated Git metadata rule.

`compiler/dune` uses release CPPO definitions in development builds, excludes
`test/` and `playground/` from default traversal, and adds `project-libs` to
build the full Stdlib and JS runtime. `compiler/jscomp/dune` excludes the
upstream runtime tests from default traversal. These exclusions preserve the
sources for NAT-845, which can re-enable them with Node/Reason dependencies.
Project `dune build @runtest` runs hello and Cram; `make test` also runs the
Python runtime tests. `make test-upstream` is the fast JS smoke check until
NAT-845 wires the full upstream suite. Both smoke tests depend on the in-tree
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
- `jscomp/core/py_js_ffi_shim.ml`
- `jscomp/core/py_pass_scope.ml`
- `jscomp/core/py_pass_tco.ml`
- `jscomp/dune`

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
   Dune's link commands use in-tree compiler libraries. When NAT-845 lands,
   also run its full pinned upstream suite.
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
