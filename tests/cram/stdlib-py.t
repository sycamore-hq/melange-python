  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/

SPDX-License-Identifier: MIT

The explicit include directory selects the independent Python interfaces.
No implicit Stdlib or JS include path is available to this compiler action.

  $ export MELANGELIB= OCAML_COLOR=never
  $ cat > probe.ml <<'ML'
  > let xs : int list = []
  > let map = List.map
  > let qualified = Stdlib.List.map
  > let identity = Sys.opaque_identity
  > ML
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -c probe.ml

The bootstrap intentionally omits the promise-bearing Domain API.

  $ cat > excluded.ml <<'ML'
  > let join = Domain.join
  > ML
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -c excluded.ml 2>/dev/null
  [2]

Excluded modules have no aliases in the Python prelude.

  $ printf 'let f = Stdlib.Obj.magic\n' > obj.ml
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -c obj.ml 2>/dev/null
  [2]
  $ printf 'let f = Stdlib.Marshal.to_string\n' > marshal.ml
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -c marshal.ml 2>/dev/null
  [2]

The compiled signature must expose no JS externals or attributes.

  $ printf 'include module type of Stdlib\n' > inspect.mli
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -i inspect.mli > signature.txt
  $ grep -E '"String"|mel\.' signature.txt
  [1]

Building Atomic also installs its implementation dependency and runtime.

  $ (cd ../../stdlib-py/dist && env -u PYTHONPATH python3 -c 'import Atomic; assert Atomic.get(Atomic.make(42)) == 42; print("Atomic works")')
  Atomic works

Excluded alias attributes must not attach to the selected Domain alias.

  $ printf 'module D = Stdlib.Domain\n' > domain_alias.ml
  $ melc --target python -nostdlib -I ../../stdlib-py/dist -alert +unstable -c domain_alias.ml 2> domain-alert.txt
  $ grep -c 'The Domain interface may change' domain-alert.txt
  1
  $ grep -c 'The Effect interface may change' domain-alert.txt
  0
  [1]
