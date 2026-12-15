# SPDX-License-Identifier: MIT
"""M7 inventory coverage, reproducibility and lexical precision."""
import importlib.util
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tomllib

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/classify_melange_tests.py'
spec = importlib.util.spec_from_file_location('classify_melange_tests', SCRIPT)
classifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(classifier)


def test_inventory_and_summary():
    document = tomllib.loads((ROOT / classifier.OUTPUT).read_text())
    entries = document['files']
    paths = [e['path'] for e in entries]
    assert paths == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / classifier.SOURCE).rglob('*.ml'))
    assert len(paths) == len(set(paths))
    counts = Counter(e['status'] for e in entries)
    assert set(counts) == {'applicable', 'skip', 'support'}
    summary = document['summary']
    assert summary['total'] == len(entries)
    assert summary['test_total'] == counts['applicable'] + counts['skip']
    assert summary['total'] - summary['test_total'] == counts['support']
    for status, count in counts.items():
        assert summary[status] == count
    assert summary['skip_by_reason'] == Counter(e['reason_category'] for e in entries if e['status'] == 'skip')
    for entry in entries:
        assert entry['reason_category'] and entry['reason']
        if entry['status'] == 'skip':
            assert ':' in entry['reason'] and 'line ' in entry['reason']
        assert all((ROOT / p).is_file() for p in entry.get('support_deps', []))
    assert next(e for e in entries if e['path'].endswith('/mt.ml'))['status'] == 'support'


def test_determinism_and_check(tmp_path):
    output = tmp_path / 'classification.toml'
    def run(*args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True)
    assert run('--check').returncode == 0
    assert run('--output', output).returncode == 0
    expected = (ROOT / classifier.OUTPUT).read_bytes()
    assert output.read_bytes() == expected
    assert run('--output', output).returncode == 0
    assert output.read_bytes() == expected
    assert run('--output', output, '--check').returncode == 0
    output.write_bytes(expected + b'\n')
    assert run('--output', output, '--check').returncode == 1
    output.unlink()
    assert run('--output', output, '--check').returncode == 1


@pytest.mark.parametrize('source', [
    '(* Js.log (* Marshal Unix *) *) let () = assert true',
    'let s = "Js.log Marshal Unix React Effect [%raw"',
    'let s = {tag|Js.log " Unix (* Marshal *)|tag}',
    '(* "*)" (* Unix *) Js.log *) let x = 1',
    'external f : int -> int = "%identity"',
    'external f : int -> int = "caml_abs_float"',
    "let x : 'a option = None",
    "let x = '\"' (* Unix *)",
    'let x = Belt.Map.Int.empty',
])
def test_portable(source):
    assert classifier.classify(source)['status'] == 'applicable'


@pytest.mark.parametrize('source,category,evidence', [
    ('Js.log "hi"', 'javascript_api', 'Js'),
    ('open Js', 'javascript_api', 'open Js'),
    ('let x = [%raw {| Unix |}]', 'raw_javascript', '[%raw'),
    ('[%%mel.raw "x"]', 'raw_javascript', '[%%mel.raw'),
    ('external f : int -> int = "f" [@@mel.send]', 'javascript_ffi', '[@@mel.send'),
    ('external f : int -> int = "console.log"', 'javascript_ffi', '"console.log"'),
    ('let f = Effect.perform', 'effects', 'Effect'),
    ('let f = Marshal.to_string', 'marshal', 'Marshal'),
    ('let f = Unix.time', 'unix', 'Unix'),
    ('let f = React.createElement', 'react', 'React'),
    ('let f = Js.Promise.resolve', 'promises', 'Js.Promise'),
    ('let f = Str.regexp', 'str', 'Str.'),
    ('module rec A : S = B', 'recursive_modules', 'module rec'),
])
def test_exclusion(source, category, evidence):
    entry = classifier.classify(source)
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == category
    assert evidence in entry['reason']
    assert entry['reason'].endswith('(line 1)')


def test_helper_discovery(tmp_path):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'helper.ml').write_text('let answer = 42')
    (tree / 'case.ml').write_text('let () = assert (Helper.answer = 42)')
    (tree / 'compile_only.ml').write_text('type t = A | B')
    (tree / 'a.ml').write_text('let x = 1')
    entries = {Path(e['path']).name: e for e in classifier.inventory(tmp_path)}
    assert entries['helper.ml']['status'] == 'support'
    assert entries['case.ml']['status'] == 'applicable'
    assert entries['case.ml']['support_deps'] == [str(classifier.SOURCE / 'helper.ml')]
    assert entries['compile_only.ml']['status'] == 'applicable'
    assert entries['a.ml']['status'] == 'applicable'  # constructor A is not an import


def test_excluded_dependency_and_harness_replacement(tmp_path):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'mt.ml').write_text('let log = Js.log')
    (tree / 'helper.ml').write_text('let log x =\n  let () = Js.log x in x')
    (tree / 'case.ml').write_text('let () = Helper.log 42')
    (tree / 'portable.ml').write_text('let () = Mt.from_pair_suites []')
    entries = {Path(e['path']).name: e for e in classifier.inventory(tmp_path)}
    assert entries['helper.ml']['status'] == 'support'
    assert entries['case.ml']['status'] == 'skip'
    assert entries['case.ml']['reason_category'] == 'javascript_api'
    assert 'dependency compiler/jscomp/test/helper.ml' in entries['case.ml']['reason']
    assert entries['portable.ml']['status'] == 'applicable'
