<!-- SPDX-License-Identifier: MIT -->

# Release installation and procedure

## Installing v0.1.0 from the release tag

Use Git, opam, **Python 3.12+**, and an **OCaml 5.3.0** switch.
The v0.1.0 opam package pins and installs **Dune 3.24.2**. The Dune language version
is 3.21 (`(lang dune 3.21)` in [dune-project](../dune-project) and the
[template](../templates/basic/dune-project)). Ensure `python3` selects Python 3.12 or newer.
v0.1.0 is **not yet published to PyPI** or the **public opam-repository**.
The compiler is installed through a Git opam pin; the standalone runtime is
built or installed locally from the tagged source tree or source archive.
See the [README](../README.md#installation) and
[package naming contract](adr/0005-packaging-names.md).
For v0.1.0, `doc/melange-python/CHANGES.md` joins the six documentation/license
files recorded by the original ADR 0005 decision: seven installed files in
`doc/melange-python/`.

Pin the release tag and install the `melange-python` opam package (`0.1.0`):

If this is a new opam installation, run `opam init --bare` before creating the
switch. Existing initialized opam roots can proceed directly to switch creation.

```sh
opam switch create melange-python ocaml-base-compiler.5.3.0
eval "$(opam env --switch=melange-python --set-switch)"
opam pin add --no-action melange-python git+https://github.com/sycamore-hq/melange-python.git#v0.1.0
opam install melange-python
```

The opam solver installs exactly Dune 3.24.2 and the compiler dependencies. The installation
includes `melpy`, `melpy-ppx`, compiled Python Stdlib/Belt and the runtime.
`melpy --where` prints their relocatable import root.

### Standalone Python runtime

Clone the tag for the runtime and template sources:

```sh
git clone --branch v0.1.0 --depth 1 https://github.com/sycamore-hq/melange-python.git
cd melange-python
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install ./runtime/python
python3 -c 'import melange_runtime; print(melange_runtime.__version__)'
```

The version output is `0.1.0`. An extracted GitHub source archive for `v0.1.0`
can replace the clone: enter its root and run the same venv and pip commands.
To build a wheel and sdist from that source root instead:

```sh
python3 -m pip install build
python3 -m build runtime/python
python3 -m pip install runtime/python/dist/melange_runtime-0.1.0-py3-none-any.whl
# Or: python3 -m pip install runtime/python/dist/melange_runtime-0.1.0.tar.gz
```

The MIT distribution `melange-runtime` provides only `melange_runtime`, not
compiled Stdlib or Belt. A separate pip installation is unnecessary for the
template below: `PYTHONPATH="$(melpy --where)"` provides all three from opam.
Standalone deployments must supply the compiled library modules their programs
import. See the [runtime instructions](../runtime/python/README.md).

### Build and run the starter template

From the tagged source root, copy [templates/basic/](../templates/basic/)
outside the repository and use the installed compiler's opam environment:

```sh
cp -R templates/basic ../my-melange-python-app
cd ../my-melange-python-app
melpy dune-rules --check bin
dune build
(cd _build/default/bin/dist && PYTHONPATH="$(melpy --where)" python3 -m Hello)
(cd _build/default/bin/dist && PYTHONPATH="$(melpy --where)" python3 -m Ffi_sqrt)
```

`Hello` prints `hello` followed by a newline. `Ffi_sqrt` prints
`1.4142135623730951` followed by a newline, using Python's `math.sqrt(2.0)`.
Alternatively, run the files from the new project root:

```sh
PYTHONPATH="$(melpy --where)" python3 _build/default/bin/dist/Hello.py
PYTHONPATH="$(melpy --where)" python3 _build/default/bin/dist/Ffi_sqrt.py
```

For a relocated installation put its `bin` on `PATH` and `lib` on `OCAMLPATH`
first. After source/dependency changes run `melpy dune-rules bin` and commit
its generated rules; never edit `dune.inc` manually. See the
[template README](../templates/basic/README.md) and [Dune guide](dune-rules.md).

## Release procedure and verification checklist

The Coordinator performs these steps for `vX.Y.Z` (initially `v0.1.0`). Record
full commit IDs, exact check results and CI/release URLs in NAT-844. A release
must use a tested `main` commit and pass independent review.

1. Synchronize versions. The single source of truth is
   [runtime/python/melange_runtime/__init__.py](../runtime/python/melange_runtime/__init__.py).
   When preparing a new version, change it there, then run these commands
   from the repository root in the project opam environment:

   ```sh
   python3 scripts/package_version.py --write
   python3 scripts/package_version.py --check
   dune build melange-python.opam
   opam lint --strict melange-python.opam
   git diff --exit-code -- melange-python.opam
   ```

   `--write` updates Dune and generated opam metadata; it is needed only when
   changing the version. Commit those updates before the final build/diff
   check. The version helper also validates Python build metadata. See
   [the helper](../scripts/package_version.py).
2. Merge [CHANGES.md](../CHANGES.md) and this release guide through an ordinary
   pull request with independent review of the exact head commit. The PR must
   record required project tests, version checks, documentation link checks,
   and results on Python 3.12 and the latest available stable CPython. Follow
   [the contribution procedure](../CONTRIBUTING.md).
3. Verify that the selected `main` commit passes **both**
   [ci.yml](../.github/workflows/ci.yml) and
   [clean-install.yml](../.github/workflows/clean-install.yml). Record both
   run URLs and the full tested commit. Confirm the release notes and versions
   match that commit before tagging.
4. Check for the target tag locally and on origin **before** creating or
   pushing a tag. Replace `TESTED_MAIN_SHA` below with the full tested `main`
   commit from Step 3. Fetch the branch without importing tags, then inspect
   the two tag locations separately:

   ```sh
   git fetch --no-tags origin main
   git tag --list v0.1.0
   git ls-remote --tags origin refs/tags/v0.1.0 'refs/tags/v0.1.0^{}'
   ```

   Stop on command errors; an unsuccessful remote lookup is not proof of
   absence. Do not replace or force-push an existing release tag. Resolve any
   mismatch before proceeding. Both push paths use `--no-follow-tags` so that
   `push.followTags=true` cannot publish other reachable annotated tags.
   Handle the observed state as follows:

   - **Absent locally and on origin:** create an annotated tag on the tested
     commit, push it without force, then inspect origin:

     ```sh
     git tag -a v0.1.0 TESTED_MAIN_SHA -m 'Melange Python v0.1.0'
     git rev-parse refs/tags/v0.1.0
     git push --no-follow-tags origin refs/tags/v0.1.0
     git ls-remote --tags origin refs/tags/v0.1.0 'refs/tags/v0.1.0^{}'
     ```

     Verify both remote lines: `refs/tags/v0.1.0` must identify the local tag
     object, and the peeled `refs/tags/v0.1.0^{}` must equal `TESTED_MAIN_SHA`.
     Missing output, a missing peeled line, or a different commit blocks Step 5.

   - **Present locally only (interrupted push):** verify the existing local
     tag before retrying its publication:

     ```sh
     git cat-file -t refs/tags/v0.1.0
     git rev-parse 'refs/tags/v0.1.0^{commit}'
     git rev-parse refs/tags/v0.1.0
     ```

     Require type `tag` (an annotated tag), peeled commit `TESTED_MAIN_SHA`,
     and record the tag object ID. Resolve any mismatch before proceeding;
     never recreate the local tag. Push the verified local-only tag without
     force, then inspect origin:

     ```sh
     git push --no-follow-tags origin refs/tags/v0.1.0
     git ls-remote --tags origin refs/tags/v0.1.0 'refs/tags/v0.1.0^{}'
     ```

     Require the remote tag object ID to match the recorded local object and
     its peeled `refs/tags/v0.1.0^{}` to equal `TESTED_MAIN_SHA` before Step 5.
     If the push fails or is interrupted again, restart these checks; local
     presence alone does not mean the tag was published.

   - **Present on origin:** the remote lookup must show both the tag object
     line and an annotated tag's peeled `refs/tags/v0.1.0^{}` line. Require
     the peeled commit to equal `TESTED_MAIN_SHA`. If a local tag also exists,
     run the local type/object/commit checks above: it must be annotated, its
     commit must equal `TESTED_MAIN_SHA`, and its object ID must match origin.
     Resolve any mismatch before proceeding; do not replace or force-push.
     With the remote annotated tag verified, continue to Step 5.

5. Verify **clean-install.yml on the tag**, recording its run URL and commit.
   It must pass on Python 3.12 and verify both exact outputs, `hello` and
   `1.4142135623730951` (each newline-terminated), after removing the development
   checkout. A passing branch run alone does not satisfy this step.
6. Create the GitHub Release for that tested tag, using the corresponding
   version's notes from `CHANGES.md`. Verify its tag and commit, then record
   the release URL, tag, full commit and both workflow results in NAT-844.
   This procedure publishes a GitHub source release; PyPI and public
   opam-repository publication remain separate work.
