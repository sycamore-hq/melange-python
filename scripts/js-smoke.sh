#!/bin/sh
# Prove the JavaScript target still emits console.log for print_endline.
# Melange's upstream blackbox suite is not in this tree; see docs/adr/0001.
set -eu
cd "$(dirname "$0")/.."
prefix=$(ocamlfind query melange)
export MELANGELIB="$prefix/melange:$prefix/js/melange"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf 'let () = print_endline "hello"\n' > "$tmp/hello.ml"
dune exec -- melpy -o "$tmp/hello.js" "$tmp/hello.ml" >/dev/null
js=$tmp/hello.js
if [ ! -f "$js" ]; then
  echo "js smoke: melpy did not write $js" >&2
  ls -la "$tmp" >&2
  exit 1
fi
grep -q 'console\.log("hello")' "$js"
test ! -f "$tmp/hello.py"
echo "js smoke: ok"
