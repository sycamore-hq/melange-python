#!/bin/sh
# Prove the JavaScript target still emits console.log for print_endline.
# Run make test-upstream for the full pinned upstream blackbox suite.
set -eu
cd "$(dirname "$0")/.."
dune build compiler/bin/melpy_main.exe @@compiler/project-libs
root=$(pwd)
export MELANGELIB="$root/_build/default/compiler/jscomp/stdlib/.stdlib.objs/melange:$root/_build/default/compiler/jscomp/runtime/.js.objs/melange"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
printf 'let () = print_endline "hello"\n' > "$tmp/hello.ml"
dune exec -- melpy --target js -o "$tmp/hello.js" "$tmp/hello.ml" >/dev/null
js=$tmp/hello.js
if [ ! -f "$js" ]; then
  echo "js smoke: melpy did not write $js" >&2
  ls -la "$tmp" >&2
  exit 1
fi
grep -q 'console\.log("hello")' "$js"
test ! -f "$tmp/hello.py"
echo "js smoke: ok"
