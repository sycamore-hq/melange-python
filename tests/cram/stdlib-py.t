SPDX-License-Identifier: MIT

The explicit include directory selects the independent Python interfaces.
No implicit Stdlib or JS include path is available to this compiler action.

  $ export MELANGELIB= OCAML_COLOR=never
  $ cat > probe.ml <<'ML'
  > let xs : int list = []
  > let map = List.map
  > let identity = Sys.opaque_identity
  > ML
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -c probe.ml

The bootstrap intentionally omits the promise-bearing Domain API.

  $ cat > excluded.ml <<'ML'
  > let join = Domain.join
  > ML
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -c excluded.ml 2>/dev/null
  [2]
