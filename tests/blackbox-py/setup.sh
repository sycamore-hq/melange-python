# SPDX-License-Identifier: MIT
# Dune supplies checkout-built tools and all library inputs in its sandbox.
BLACKBOX_ROOT="$PWD/../.."
export MELANGELIB="$BLACKBOX_ROOT/stdlib-py/dist:$BLACKBOX_ROOT/belt-py/dist"
export PYTHONPATH="$BLACKBOX_ROOT/runtime/python:$MELANGELIB:$PWD"
melc_python() {
  "$BLACKBOX_ROOT/compiler/bin/melc_main.exe" --target python \
    -ppx "$BLACKBOX_ROOT/compiler/bin/melppx.exe" \
    -I "$BLACKBOX_ROOT/stdlib-py/dist" -I "$BLACKBOX_ROOT/belt-py/dist" \
    -w -107 "$@"
}
run_python() {
  "${MELANGE_PYTHON_BIN:-python3}" "$@"
}

compile() {
  melc_python -o X.py "$@"
}
compile_default() {
  melc_python "$@"
}
