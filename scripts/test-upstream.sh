#!/bin/sh
# MIT. Run unchanged pinned blackbox cases with this checkout's compiler.
set -eu
case "$#:$*" in
  0:) audit_all=false ;;
  1:--audit-all) audit_all=true ;;
  *) echo "usage: $0 [--audit-all]" >&2; exit 2 ;;
esac
cd "$(dirname "$0")/.."
root=$(pwd -P)
for tool in node jq tree refmt ocamlmerlin; do
  command -v "$tool" >/dev/null || {
    echo "upstream: missing $tool (see compiler/UPSTREAM.md)" >&2
    exit 1
  }
done
# A separate build rooted at compiler/ preserves upstream's INSIDE_DUNE paths
# and local-install package resolution for the nested Dune builds in Cram.
mkdir -p "$root/_build"
build="$root/_build/upstream"
# Cram and nested Dune builds can exceed a small tmpfs /tmp.
mkdir -p "$root/_build/upstream-tmp"
TMPDIR="$root/_build/upstream-tmp"
export TMPDIR
DUNE_CACHE=disabled
export DUNE_CACHE
# Cram output targets may otherwise retain a previous failed run.
dune clean --root compiler --build-dir "$build"
export MELANGE_LIB="$build/install/default/lib"
echo 'upstream: Melange ddc1436070616766f45e5000b7822c7156c36515'
echo "upstream: Node $(node --version)"
dune build --root compiler --build-dir "$build" @install @runtime-export/runtime-export
# Some upstream cases deliberately disable stdlib emission and load its JS
# through Node lookup instead. Use only the runtime exported by this build.
ln -s . "$build/default/runtime-export/packages/node_modules"
NODE_PATH="$build/default/runtime-export/packages"
export NODE_PATH
# Node reports the real executable path; keep command -v consistent for Cram.
PATH="$(dirname "$(readlink -f "$(command -v node)")"):$PATH"
export PATH
compiler="$build/default/bin/melc_main.exe"
resolved=$(dune exec --root compiler --build-dir "$build" -- sh -c 'readlink -f "$(command -v melc)"')
test "$resolved" = "$compiler" || {
  echo "upstream: unexpected melc: $resolved" >&2
  exit 1
}
echo "upstream: compiler $resolved"
"$compiler" --version
echo 'upstream: target JavaScript (upstream melc default; --target js probe below)'
# Confirm the target before running the unchanged cases, whose melc invocations
# use the upstream JavaScript default. No installed opam Melange is used.
MELANGELIB="$build/default/jscomp/stdlib/.stdlib.objs/melange:$build/default/jscomp/runtime/.js.objs/melange"
export MELANGELIB
probe=$(mktemp -d)
trap 'rm -rf "$probe"' EXIT HUP INT TERM
printf 'let () = print_endline "hello"\n' > "$probe/hello.ml"
"$compiler" --target js -o "$probe/hello.js" "$probe/hello.ml"
grep -q 'console\.log("hello")' "$probe/hello.js"
"$compiler" -o "$probe/default.js" "$probe/hello.ml"
cmp "$probe/hello.js" "$probe/default.js"
if "$audit_all"; then
  echo 'upstream: unfiltered audit of all 140 pinned blackbox cases (no exclusions)'
  echo "upstream: dune build --root compiler --build-dir $build --force @@test/blackbox-tests/runtest"
  dune build --root compiler --build-dir "$build" --force @@test/blackbox-tests/runtest
else
  # Each Cram case has its own Dune alias, including directory-form .t cases.
  python3 scripts/run-upstream-js.py --build-dir "$build"
fi
