#!/bin/sh
# Check the toolchain this repo builds with, and install pytest.
# Vendored Melange 7.0.1-53 requires OCaml 5.3.0. This script reuses the current
# opam switch. It does not create an OCaml 5.6 switch.
set -eu
cd "$(dirname "$0")/.."
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else "Python 3.12 or newer is required, found " + sys.version)'
command -v opam >/dev/null
if [ "$(ocaml -vnum)" != 5.3.0 ]; then
  echo "OCaml 5.3.0 is required; found $(ocaml -vnum)" >&2
  exit 1
fi
mkdir -p "$HOME/.cache/opam-tmp"
export TMPDIR="$HOME/.cache/opam-tmp"
# CI calls this same script: no separately maintained dependency list.
opam install -y dune.3.24.2 cmdliner.2.1.2 cppo.1.8.0 dune-build-info.3.24.2 ppxlib.0.39.0 menhir.20260209 reason.3.18.0 merlin.5.6-503
py=$(command -v python3)
if [ ! -x .venv/bin/python ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv .venv --python "$py"
  else
    "$py" -m venv .venv
  fi
fi
if command -v uv >/dev/null 2>&1; then
  uv pip install --python .venv/bin/python -e runtime/python pytest PyYAML markdown-it-py build "hatchling>=1.33"
else
  .venv/bin/python -m pip install -e runtime/python pytest PyYAML markdown-it-py build "hatchling>=1.33"
fi
.venv/bin/python -c 'import melange_runtime'
echo "setup-dev: ok (ocaml $(ocaml -vnum), $(.venv/bin/python -c 'import sys; print("python %d.%d.%d" % sys.version_info[:3])'))"
