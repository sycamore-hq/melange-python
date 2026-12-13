# SPDX-License-Identifier: MIT
"""The bootstrap must use every selected signature without JS/unsupported edges."""
import importlib.util
import os
import re
import shutil

import pytest
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('stdlib_py', ROOT / 'scripts/stdlib_py.py')
stdlib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stdlib)


def test_selected_interfaces_and_committed_rules(tmp_path):
    assert len(stdlib.selected()) == 45
    rules = stdlib.generate(ROOT / 'stdlib-py')
    assert rules == (ROOT / 'stdlib-py/dune.inc').read_text()
    assert 'compiler/jscomp/stdlib/.stdlib.objs' not in rules
    for stem in stdlib.selected():
        assert f'dist/{stem}.cmi' in rules
    for stem in ('stdlib', 'float', 'domain', 'lazy'):
        target = tmp_path / f'{stem}.mli'
        stdlib.prepare(stem, 'mli', target)
        text = target.read_text()
        assert '[@@mel.scope' not in text
        if stem == 'domain':
            assert 'val join :' not in text
        if stem == 'lazy':
            assert 'module Mutexed : sig' not in text
        if stem == 'stdlib':
            assert 'module Arg =' not in text
            assert 'external ( + )' in text
            assert 'module List = List' in text
            assert 'module Obj =' not in text
            assert 'module Marshal =' not in text
            assert 'external string_of_int : int -> string = "caml_string_of_int"' in text
            assert '"String"' not in text
    subprocess.run([sys.executable, str(ROOT / 'scripts/gen_py_rules.py'),
                    'stdlib-py', '--stdlib', '--check'], cwd=ROOT, check=True)


def test_source_locations_and_lazy_aliases(tmp_path):
    for stem in stdlib.selected():
        for ext in ('ml', 'mli'):
            target = tmp_path / f'{stem}.{ext}'
            stdlib.prepare(stem, ext, target)
            text = target.read_text()
            assert '"<stdin>"' not in text
            original = stdlib.source(stem, ext)
            if original:
                override = ROOT / "stdlib-py/overrides" / f"{stem}.{ext}"
                expected = override.relative_to(ROOT).as_posix() if override.exists() else f"compiler/jscomp/stdlib/{original}"
                assert expected in text
    text = (tmp_path / 'stdlib.mli').read_text()
    for stem in stdlib.selected():
        unit = stem[0].upper() + stem[1:]
        # Upstream exposes public aliases; bootstrap internals/Std_exit are private.
        if f'module {unit} ' in (stdlib.UPSTREAM / 'stdlib.cppo.mli').read_text():
            assert f'module {unit} = {unit}' in text


def test_atomic_builds_dependency_and_runtime_from_clean_sandbox(tmp_path):
    # A separate Dune build directory proves this single target owns its closure.
    import os
    build_dir = tmp_path / 'clean-build'
    subprocess.run(['dune', 'build', '--build-dir', str(build_dir), '--sandbox=symlink',
                    'stdlib-py/dist/Atomic.py'], cwd=ROOT, check=True,
                   capture_output=True, text=True)
    dist = build_dir / 'default/stdlib-py/dist'
    assert (dist / 'CamlinternalAtomic.py').exists()
    assert (dist / '.melange-python-cmj/camlinternalAtomic.cmj').exists()
    assert (dist / 'melange_runtime').is_dir()
    environment = os.environ.copy()
    environment.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-c',
                    'import Atomic; assert Atomic.get(Atomic.make(42)) == 42'],
                   cwd=dist, env=environment, check=True)


def source_locations(text):
    import re
    filename, number = None, 1
    for line in text.splitlines():
        directive = re.fullmatch(r'# (\d+) "([^"]+)"', line)
        if directive:
            number, filename = int(directive[1]), directive[2]
        else:
            yield filename, number, line
            number += 1


def test_exact_declaration_locations_and_excluded_attributes(tmp_path):
    for stem, declaration, expected in (
        ('domain', 'val before_first_spawn :', 58),
        ('stdlib', 'module Domain = Domain', next(i for i, line in enumerate((stdlib.UPSTREAM / 'stdlib.cppo.mli').read_text().splitlines(), 1) if line.startswith('module Domain '))),
    ):
        target = tmp_path / (stem + '.mli')
        stdlib.prepare(stem, 'mli', target)
        text = target.read_text()
        matches = [(filename, line) for filename, line, code in source_locations(text)
                   if code.startswith(declaration)]
        assert matches == [(f'compiler/jscomp/stdlib/{stdlib.source(stem, "mli")}', expected)]
        if stem == 'stdlib':
            assert 'The Domain interface may change' in text
            assert 'The Effect interface may change' not in text
            assert '@canonical Stdlib.Effect' not in text


def test_copy_sandbox_source_paths_survive_teardown(tmp_path):
    build_dir = tmp_path / 'copy-build'
    subprocess.run(['dune', 'build', '--build-dir', str(build_dir), '--sandbox=copy',
                    'stdlib-py/domain.mli'], cwd=ROOT, check=True,
                   capture_output=True, text=True)
    output = (build_dir / 'default/stdlib-py/domain.mli').read_text()
    locations = list(source_locations(output))
    assert locations
    for filename, _, _ in locations:
        assert filename == 'compiler/jscomp/stdlib/domain.mli'
        assert (ROOT / filename).is_file()
        assert '.sandbox' not in filename

def test_all_selected_sources_have_only_target_neutral_primitives(tmp_path, primitive_scanner):
    import re
    assert len(stdlib.selected()) == 45
    for stem in stdlib.selected():
        for ext in ('ml', 'mli'):
            path = tmp_path / f'{stem}.{ext}'
            stdlib.prepare(stem, ext, path)
            text = path.read_text()
            # Deliberately scan comments too: JS syntax must not linger anywhere.
            assert not re.search(
                r'\[%{1,2}\s*(?:mel\.)?(?:raw|external)\b|'
                r'\{(?:js|j)\||\[@{1,3}\s*(?:mel\.[\w.]+|u)\b|'
                r'\bJs\.|##', text), path.name
            # Every external must be an OCaml builtin or named runtime primitive.
            declarations = primitive_scanner(path)
            assert all(p.startswith(('%', 'caml_')) for p in declarations), (
                path.name, declarations)


def test_clean_interface_sandboxes(tmp_path):
    for mode in ('symlink', 'copy'):
        subprocess.run(
            ['dune', 'build', '-j', '1', '--build-dir', str(tmp_path / mode),
             '--sandbox=' + mode, '@stdlib-py/cmi'],
            cwd=ROOT, check=True, capture_output=True, text=True)


def test_upstream_js_branches_unchanged():
    import hashlib
    import json
    hashes = json.loads((ROOT / 'stdlib-py/js-branch-sha256.json').read_text())
    for name, expected in hashes.items():
        text = subprocess.check_output(
            ['cppo', '-n', '-D', 'MELANGE', '-D', 'MELANGE_RELEASE_BUILD',
             '-V', 'OCAML:5.3.0', str(ROOT / name)], text=True)
        # cppo condition boundaries may add blank lines, never JS source text.
        normalized = '\n'.join(line for line in text.splitlines() if line.strip())
        assert hashlib.sha256(normalized.encode()).hexdigest() == expected, name


@pytest.fixture
def primitive_scanner(tmp_path):
    source = tmp_path / 'stdlib_primitives.ml'
    shutil.copyfile(ROOT / 'scripts/stdlib_primitives.ml', source)
    executable = tmp_path / 'stdlib_primitives'
    subprocess.run(
        ['ocamlc', '-I', '+compiler-libs', 'ocamlcommon.cma',
         '-o', str(executable), source.name],
        cwd=tmp_path, check=True, capture_output=True, text=True)
    def scan(path):
        return set(subprocess.check_output([str(executable), str(path)],
                                           text=True).splitlines())
    return scan


def test_primitive_handoff_matches_parsed_declarations(tmp_path, primitive_scanner):
    documented = {}
    for unit, symbols in re.findall(
            r'^\| (\w+) \| (.*?) \|$',
            (ROOT / 'stdlib-py/PRIMITIVES.md').read_text(), re.M):
        if unit != 'Unit':
            documented[unit] = set(re.findall(r'`([^`]+)`', symbols))
    actual = {}
    for stem in stdlib.selected():
        symbols = set()
        for ext in ('ml', 'mli'):
            path = tmp_path / f'{stem}.{ext}'
            stdlib.prepare(stem, ext, path)
            symbols.update(primitive_scanner(path))
        if symbols:
            actual[stem[0].upper() + stem[1:]] = symbols
    assert documented == actual


def test_primitive_scanner_ignores_comments_and_strings(tmp_path, primitive_scanner):
    source = tmp_path / 'probe.ml'
    source.write_text('''(* external fake : unit -> unit = "caml_fake"
    (* nested comment *) *)
let text = {|external fake : unit -> unit = "caml_string_fake"|}
external real : unit -> unit = "caml_real" "native_name"
''')
    assert primitive_scanner(source) == {'caml_real'}


def test_all_implementations_match_python_interfaces(tmp_path):
    subprocess.run(['dune', 'build', '@stdlib-py/cmi'], cwd=ROOT, check=True)
    dist = ROOT / '_build/default/stdlib-py/dist'
    melc = ROOT / '_build/default/compiler/bin/melc_main.exe'
    environment = dict(os.environ, MELANGELIB='')
    assert len(stdlib.selected()) == 45
    for stem in stdlib.selected():
        source = tmp_path / f'{stem}.ml'
        stdlib.prepare(stem, 'ml', source)
        flags = ['-nostdlib', '-nopervasives', '-no-alias-deps',
                 '-nolabels', '-w', '-9-49-106']
        if stem not in stdlib.BOOTSTRAP:
            flags += ['-open', 'Stdlib']
        result = subprocess.run(
            [str(melc), '--target', 'python', '--mel-cmi-only',
             '--cmi-file', str(dist / f'{stem}.cmi'), *flags,
             '-I', str(dist), '-c', str(source)],
            cwd=tmp_path, env=environment, capture_output=True, text=True)
        assert result.returncode == 0, f'{stem}: {result.stdout}{result.stderr}'


def test_domain_single_domain_and_reentrant_initialization(tmp_path):
    shutil.copyfile(ROOT / 'stdlib-py/overrides/domain.ml',
                    tmp_path / 'domain_port.ml')
    (tmp_path / 'probe.ml').write_text('''module Check (D : sig
  module DLS : sig
    type 'a key
    val new_key : ?split_from_parent:('a -> 'a) -> (unit -> 'a) -> 'a key
    val get : 'a key -> 'a
    val set : 'a key -> 'a -> unit
  end
end) = struct
  let () =
    let calls = ref 0 in
    let reenter = ref (fun () -> 0) in
    let key = D.DLS.new_key (fun () ->
      incr calls;
      if !calls = 1 then (ignore (!reenter ()); 2) else 1) in
    reenter := (fun () -> D.DLS.get key);
    assert (D.DLS.get key = 1);
    assert (D.DLS.get key = 1);
    assert (!calls = 2);
    let populate = ref (fun () -> ()) in
    let key = D.DLS.new_key (fun () -> !populate (); 2) in
    populate := (fun () -> D.DLS.set key 1);
    assert (D.DLS.get key = 1);
    assert (D.DLS.get key = 1);
    print_endline "1 1"
end
module Native = Check(Domain)
module Port = Check(Domain_port)
let () =
  let (_ : Domain_port.id) = Domain_port.self () in
  let (_ : int) = Domain_port.self_index () in
  assert ((Domain.self () :> int) = Domain_port.self ());
  assert (Domain.self_index () = Domain_port.self_index ());
  assert (Domain_port.self () = 0 && Domain_port.self_index () = 0)
''')
    subprocess.run(['ocamlc', '-o', 'probe', 'domain_port.ml', 'probe.ml'],
                   cwd=tmp_path, check=True, capture_output=True, text=True)
    assert subprocess.check_output([str(tmp_path / 'probe')], text=True) == '1 1\n1 1\n'
