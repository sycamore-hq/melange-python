# SPDX-License-Identifier: MIT
# Dune supplies checkout-built tools and all library inputs in its sandbox.
BLACKBOX_ROOT="$PWD/../.."
export MELANGELIB="$BLACKBOX_ROOT/stdlib-py/dist:$BLACKBOX_ROOT/belt-py/dist"
export PYTHONPATH="$BLACKBOX_ROOT/runtime/python:$MELANGELIB:$PWD"
compile() {
  "$BLACKBOX_ROOT/compiler/bin/melc_main.exe" --target python \
    -ppx "$BLACKBOX_ROOT/compiler/bin/melppx.exe" \
    -I "$BLACKBOX_ROOT/stdlib-py/dist" -I "$BLACKBOX_ROOT/belt-py/dist" \
    -w -107 -o X.py "$@"
}
run_python() {
  "${MELANGE_PYTHON_BIN:-python3}" "$@"
}
