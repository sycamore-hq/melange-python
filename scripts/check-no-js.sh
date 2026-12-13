#!/bin/sh
# Verify exact tracked/approved/hashed JS coverage and unchanged upstream bytes.
set -eu
cd "$(dirname "$0")/.."
python3 scripts/check-upstream.py
echo "check-no-js: ok"
