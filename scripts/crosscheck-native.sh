#!/bin/sh
# SPDX-License-Identifier: MIT
# Keep all native build artifacts private and honor the caller's TMPDIR.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/melpy-native.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
python3 "$root/scripts/crosscheck-native.py" --work "$work" "$@"
