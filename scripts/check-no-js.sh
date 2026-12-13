#!/bin/sh
# Fail when a tracked JavaScript file is not listed in scripts/js-allowlist.txt.
set -eu
cd "$(dirname "$0")/.."
allow=scripts/js-allowlist.txt
tracked=$(mktemp)
allowed=$(mktemp)
trap 'rm -f "$tracked" "$allowed"' EXIT
git ls-files '*.js' '*.mjs' '*.cjs' | sort -u > "$tracked"
grep -E -v '^(#|[[:space:]]*$)' "$allow" | sort -u > "$allowed" || true
extra=$(comm -23 "$tracked" "$allowed" || true)
if [ -n "$extra" ]; then
  printf 'tracked JavaScript outside %s:\n%s\n' "$allow" "$extra" >&2
  exit 1
fi
python3 scripts/check-upstream.py
echo "check-no-js: ok"
