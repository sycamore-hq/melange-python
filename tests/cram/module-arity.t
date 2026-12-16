SPDX-License-Identifier: MIT

Python metadata preserves arity without importing JavaScript optimization IR.

  $ export MELANGELIB="../../stdlib-py/dist:../../stdlib-py/dist/.melange-python-cmj:../../compiler/jscomp/runtime/.js.objs/melange"
  $ unset PYTHONPATH
  $ cp ../../stdlib-py/dist/*.py .
  $ mkdir -p .melange-python-cmj
  $ cp ../../stdlib-py/dist/.melange-python-cmj/*.cmj .melange-python-cmj/
  $ cat > b.ml <<'ML'
  > let add x y = x + y
  > let make_adder x = if x = 0 then (fun y -> y) else (fun y -> x + y)
  > let from x y = x + y
  > let add' x y = x + y
  > let __dict__ x y = x + y
  > ML
  $ cat > b.mli <<'ML'
  > val __dict__ : int -> int -> int
  > val add' : int -> int -> int
  > val from : int -> int -> int
  > val make_adder : int -> (int -> int)
  > val add : int -> int -> int
  > ML
  $ melpy --target js -I . b.mli
  $ melpy --target js -I . b.ml > b.js
  $ cp b.cmj saved.cmj
  $ melpy -I . --target python --mel-cross-module-opt b.ml
  $ cmp b.cmj saved.cmj
  $ test -f .melange-python-cmj/b.cmj

The versioned payload contains arities, purity and the emitted Python digest.

  $ cat > inspect.ml <<'ML'
  > type lam_arity = Arity_info of int list * bool | Arity_na
  > type arity = Single of lam_arity | Submodule of lam_arity array
  > type metadata = { exports : (string * arity) array; pure : bool; py_digest : Digest.t }
  > let () =
  >   let ch = open_in_bin ".melange-python-cmj/b.cmj" in
  >   assert (input_line ch = "MelangePythonCMJ2");
  >   let m : metadata = Marshal.from_channel ch in
  >   assert (pos_in ch = in_channel_length ch);
  >   assert (Obj.size (Obj.repr m) = 3);
  >   assert (m.py_digest = Digest.file "B.py");
  >   Array.iter (fun pair -> assert (Obj.size (Obj.repr pair) = 2)) m.exports;
  >   assert (Array.to_list m.exports |> List.assoc "add" = Single (Arity_info ([2], false)));
  >   assert (Array.to_list m.exports |> List.assoc "make_adder" = Single (Arity_info ([1; 1], false)));
  >   close_in ch
  > ML
  $ ocaml inspect.ml

  $ cat > a.ml <<'ML'
  > let result = B.add 1 2
  > ML
  $ melpy -I . --target python --mel-cross-module-opt a.ml
  $ grep 'B.add(1, 2)' A.py
      result = B.add(1, 2)
  $ grep -i curry A.py
  [1]
  $ python3 -c 'import A; print(A.result)' > python.out
  $ mkdir -p native-src
  $ cp b.ml b.mli a.ml native-src/
  $ printf '%s\n' 'let () = print_int A.result; print_newline ()' > native-src/main.ml
  $ (cd native-src && ocamlc -c b.mli && ocamlc -o native b.ml a.ml main.ml)
  $ native-src/native > native.out
  $ cmp native.out python.out
  $ cat python.out
  3

Partial applications and staged [1; 1] arities retain the Curry adapter.

  $ cat > cases.ml <<'ML'
  > let () =
  >   let f = B.add 1 in print_int (f 2); print_newline ();
  >   print_int (B.make_adder 1 2); print_newline ();
  >   print_int (B.from 2 3); print_newline ();
  >   print_int (B.add' 3 4); print_newline ();
  >   print_int (B.__dict__ 4 5); print_newline ()
  > ML
  $ melpy -I . --target python cases.ml
  $ python3 Cases.py > python.out
  $ cp cases.ml native-src/
  $ (cd native-src && ocamlc -o native b.ml cases.ml)
  $ native-src/native > native.out
  $ cmp native.out python.out
  $ cat python.out
  3
  3
  5
  7
  9

Lookup searches Python metadata below -I directories, and never uses JS fallback.

  $ mkdir first second out
  $ cp b.cmi second/
  $ mv B.py second/
  $ mv .melange-python-cmj second/
  $ melpy -I . --target python -I first -I second -o out/A.py a.ml
  $ grep 'B.add(1, 2)' out/A.py
      result = B.add(1, 2)
  $ rm -r second/.melange-python-cmj
  $ cp second/B.py B.py
  $ melpy -I . --target python a.ml
  $ grep 'curry._2(B.add, 1, 2)' A.py
      result = curry._2(B.add, 1, 2)
  $ python3 -c 'import A; print(A.result)'
  3

Only canonical importable output names publish metadata.

  $ rm b.mli
  $ melpy -I . --target python -o out/custom.py b.ml
  $ test ! -e out/.melange-python-cmj/b.cmj
  $ melpy -I . --target python -o out/B.py b.ml
  $ test -f out/.melange-python-cmj/b.cmj
  $ melpy -I . --target python -o out/A.py a.ml
  $ grep 'B.add(1, 2)' out/A.py
      result = B.add(1, 2)

Failed and renamed rebuilds preserve metadata for the surviving canonical module.

  $ cat > b.ml <<'ML'
  > let f x = let y = x + 1 in fun z -> y + z
  > ML
  $ melpy -I . --target python b.ml
  $ cp B.py saved.py
  $ cp .melange-python-cmj/b.cmj staged.cmj
  $ cat > b.ml <<'ML'
  > let f x z = x + 1 + z
  > external missing : int -> int = "caml_nat808_unsupported"
  > let unsupported x = missing x
  > ML
  $ melpy -I . --target python b.ml 2> failed.err
  [2]
  $ grep -o 'caml_nat808_unsupported' failed.err
  caml_nat808_unsupported
  $ cmp B.py saved.py
  $ cmp .melange-python-cmj/b.cmj staged.cmj
  $ cat > consumer.ml <<'ML'
  > let value = B.f 1 2
  > ML
  $ melpy -I . --target python consumer.ml
  $ python3 -B -c 'import Consumer; print(Consumer.value)'
  4

  $ cat > b.ml <<'ML'
  > let f x z = x + 1 + z
  > ML
  $ melpy -I . --target python -o custom.py b.ml
  $ cmp B.py saved.py
  $ cmp .melange-python-cmj/b.cmj staged.cmj
  $ melpy -I . --target python consumer.ml
  $ python3 -B -c 'import Consumer; print(Consumer.value)'
  4
  $ python3 -B -c 'import custom; print(custom.f(1, 2))'
  4
  $ melpy -I . --target python -o - b.ml
  $ cmp .melange-python-cmj/b.cmj staged.cmj

A successful canonical rebuild publishes the new arity with the new program.

  $ melpy -I . --target python -o B.py b.ml
  $ melpy -I . --target python consumer.ml
  $ grep 'B.f(1, 2)' Consumer.py
      value = B.f(1, 2)
  $ python3 -B -c 'import Consumer; print(Consumer.value)'
  4

Overwriting another unit's canonical file invalidates its old metadata.

  $ cat > other.ml <<'ML'
  > let f x = let y = x + 1 in fun z -> y + z
  > ML
  $ cp .melange-python-cmj/b.cmj flat.cmj
  $ melpy -I . --target python -o B.py other.ml
  $ cmp .melange-python-cmj/b.cmj flat.cmj
  $ melpy -I . --target python consumer.ml
  $ grep 'curry._2(B.f, 1, 2)' Consumer.py
      value = curry._2(B.f, 1, 2)
  $ python3 -B -c 'import Consumer; print(Consumer.value)'
  4

Missing Python output and manual edits also disable metadata use.

  $ mv B.py missing.py
  $ melpy -I . --target python consumer.ml
  $ grep 'curry._2(B.f, 1, 2)' Consumer.py
      value = curry._2(B.f, 1, 2)
  $ mv missing.py B.py
  $ melpy -I . --target python b.ml
  $ printf '%s\n' '# edited' >> B.py
  $ melpy -I . --target python consumer.ml
  $ grep 'curry._2(B.f, 1, 2)' Consumer.py
      value = curry._2(B.f, 1, 2)
  $ python3 -B -c 'import Consumer; print(Consumer.value)'
  4

Atomic rename replaces a read-only metadata file in a writable directory.

  $ melpy -I . --target python b.ml
  $ chmod 444 .melange-python-cmj/b.cmj
  $ cp other.ml b.ml
  $ melpy -I . --target python b.ml
  $ melpy -I . --target python consumer.ml
  $ python3 -B -c 'import Consumer; print(Consumer.value)'
  4

An unwritable metadata directory fails before replacing the surviving pair.

  $ cp B.py saved.py
  $ cp .melange-python-cmj/b.cmj staged.cmj
  $ cat > b.ml <<'ML'
  > let f x z = x + 1 + z
  > ML
  $ chmod 555 .melange-python-cmj
  $ melpy -I . --target python b.ml > failed.out 2> failed.err; status=$?; chmod 755 .melange-python-cmj; test "$status" -ne 0
  $ cmp B.py saved.py
  $ cmp .melange-python-cmj/b.cmj staged.cmj
  $ melpy -I . --target python consumer.ml
  $ python3 -B -c 'import Consumer; print(Consumer.value)'
  4
  $ python3 -c 'from pathlib import Path; assert not list(Path(".").rglob("*.tmp"))'

The first Python artifact shadows metadata from later -I directories.

  $ mkdir lib
  $ cat > lib/b.ml <<'ML'
  > let f x y = x + y
  > ML
  $ melpy -I . --target python lib/b.ml
  $ melpy -I . --target python -o out/B.py other.ml
  $ rm out/.melange-python-cmj/b.cmj
  $ cat > a.ml <<'ML'
  > let v = B.f 1 2
  > ML
  $ melpy --target python -I lib -o out/A.py a.ml
  $ grep 'curry._2(B.f, 1, 2)' out/A.py
      v = curry._2(B.f, 1, 2)
  $ python3 -B -c 'import sys; sys.path.insert(0, "out"); import A; print(A.v)'
  4

Canonical publication honors ordinary creation permissions under the umask.

  $ (umask 0022 && melpy -I . --target python lib/b.ml)
  $ python3 -c 'import stat; from pathlib import Path; assert all(stat.S_IMODE(Path(p).stat().st_mode) == 0o644 for p in ("lib/B.py", "lib/.melange-python-cmj/b.cmj"))'
  $ (umask 0077 && melpy -I . --target python lib/b.ml)
  $ python3 -c 'import stat; from pathlib import Path; assert all(stat.S_IMODE(Path(p).stat().st_mode) == 0o600 for p in ("lib/B.py", "lib/.melange-python-cmj/b.cmj"))'
