#!/bin/sh
# Check the toolchain this repo builds with, and install pytest.
# Melange 7.0.1-53 requires OCaml 5.3.x. This script reuses the current
# opam switch. It does not create an OCaml 5.6 switch.
set -eu
cd "$(dirname "$0")/.."
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else "Python 3.12 or newer is required, found " + sys.version)'
command -v opam >/dev/null
command -v dune >/dev/null
command -v ocamlfind >/dev/null
case $(ocaml -vnum) in
  5.3.*) ;;
  *)
    echo "OCaml 5.3 is required (melange 7.0.1-53). Found $(ocaml -vnum)." >&2
    exit 1
    ;;
esac
ocamlfind query melange >/dev/null
py=$(command -v python3)
if [ ! -x .venv/bin/python ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv .venv --python "$py"
  else
    "$py" -m venv .venv
  fi
fi
if command -v uv >/dev/null 2>&1; then
  uv pip install --python .venv/bin/python -e runtime/python pytest
else
  .venv/bin/python -m pip install -e runtime/python pytest
fi
.venv/bin/python -c 'import melange_runtime'
echo "setup-dev: ok (ocaml $(ocaml -vnum), $(.venv/bin/python -c 'import sys; print("python %d.%d.%d" % sys.version_info[:3])'))"
