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
    'let x = Belt.List.map [] succ',
    'let x = Domain.DLS.new_key (fun () -> 0)',
    'let x = Mutex.create ()',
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


@pytest.fixture(scope='module')
def pinned_inventory():
    return {Path(e['path']).relative_to(classifier.SOURCE).as_posix(): e
            for e in classifier.inventory(ROOT)}


def test_pinned_constructor_and_support_invariants(pinned_inventory):
    assert pinned_inventory['set_gen.ml']['status'] == 'support'
    assert pinned_inventory['string_set.ml']['status'] == 'support'
    assert pinned_inventory['string_set_test.ml']['status'] == 'applicable'
    assert classifier.classify('type t = Node of int\nlet singleton x = Node(x)')['status'] == 'applicable'
    assert classifier.classify('module N = Node')['status'] == 'skip'


def test_pinned_functor_dependencies(pinned_inventory):
    assert pinned_inventory['functors.ml']['status'] == 'applicable'
    assert not pinned_inventory['functors.ml'].get('support_deps')
    assert pinned_inventory['test_order.ml']['status'] == 'support'
    for consumer in ('a.ml', 'test_include.ml'):
        assert str(classifier.SOURCE / 'test_order.ml') in pinned_inventory[consumer]['support_deps']


@pytest.mark.parametrize('name', ['bs_set_bench.ml', 'bs_sort_test.ml'])
def test_pinned_time_extension(pinned_inventory, name):
    entry = pinned_inventory[name]
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == 'javascript_extension'
    assert '[%time' in entry['reason']


@pytest.mark.parametrize('name', ['time', 'debugger', 're', 'obj', 'external', 'node'])
@pytest.mark.parametrize('prefix', ['', 'mel.'])
def test_js_only_ppx_extensions(name, prefix):
    entry = classifier.classify(f'let x = [%{prefix}{name} "payload"]')
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == 'javascript_extension'
    assert f'[%{prefix}{name}' in entry['reason']


def test_free_module_references_and_internal_assertions(tmp_path):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    sources = {
        'helper.ml': 'let check x = assert (x > 0)\nlet impossible () = assert false',
        'case.ml': 'let () = Helper.check 1',
        'x.ml': 'let f = Js.log',
        'functor_case.ml': 'module F(X : sig val f : int end) = struct let y = X.f end',
        'argument.ml': 'type t = int',
        'consumer.ml': 'module Make(X : sig type t end) = struct end\nmodule M = Make(Argument)',
        # The X below is free before the functor parameter binds the same name.
        'scope.ml': 'let f = X.f\nmodule F(X : sig val f : int end) = struct let y = X.f end',
    }
    for name, source in sources.items():
        (tree / name).write_text(source)
    entries = {Path(e['path']).name: e for e in classifier.inventory(tmp_path)}
    assert entries['helper.ml']['status'] == 'support'
    assert entries['case.ml']['status'] == 'applicable'
    assert entries['functor_case.ml']['status'] == 'applicable'
    assert not entries['functor_case.ml'].get('support_deps')
    assert entries['argument.ml']['status'] == 'support'
    assert entries['consumer.ml']['support_deps'] == [str(classifier.SOURCE / 'argument.ml')]
    assert entries['scope.ml']['status'] == 'skip'
    assert entries['scope.ml']['support_deps'] == [str(classifier.SOURCE / 'x.ml')]


def test_pinned_parser_helpers_and_consumers(pinned_inventory):
    assert pinned_inventory['arith_parser.ml']['status'] == 'support'
    lexer = pinned_inventory['lexer_test.ml']
    assert lexer['status'] == 'skip'
    assert lexer['reason_category'] == 'excluded_stdlib'
    assert str(classifier.SOURCE / 'arith_parser.ml') in lexer['support_deps']
    assert pinned_inventory['parser_api.ml']['status'] == 'support'
    parser_test = pinned_inventory['parser_api_test.ml']
    assert parser_test['status'] == 'skip'
    assert parser_test['reason_category'] == 'excluded_stdlib'
    assert 'Lexing.' in parser_test['reason']
    # Audit of the other imported initializer-only cases: declarations differ
    # from actual output, including output in eagerly initialized submodules.
    assert pinned_inventory['promise.ml']['status'] == 'support'
    for name in ('gpr_3852_effect.ml', 'inline_const.ml', 'test_google_closure.ml',
                 'side_effect.ml', 'submodule.ml'):
        assert pinned_inventory[name]['status'] == 'skip'


def test_ast_entrypoints_distinguish_initialization_from_tests(tmp_path):
    snippets = {
        'wildcard.ml': ('let _ = parse_error;;\n# 1 "generated.ml"\nlet x = 1', False),
        'callback.ml': ('let () = Printexc.register_printer (fun _ -> assert false)', False),
        'defaults.ml': ('let () = defaults := 42', False),
        'invariant.ml': ('let check x = assert (x > 0)', False),
        'lazy_value.ml': ('let x = lazy (assert false)', False),
        'functor.ml': ('module F(X : sig end) = struct let () = assert false end', False),
        'assertion.ml': ('let () = assert true', True),
        'wild_assertion.ml': ('let _ = assert true', True),
        'bare_assertion.ml': ('assert true;;', True),
        'suite.ml': ('let () = Mt.from_pair_suites "case" []', True),
        'ounit.ml': ('let () = OUnit2.run_test_tt_main suite', True),
        'alcotest.ml': ('let () = Alcotest.run "case" []', True),
        'output.ml': ('let () = print_endline "test output"', True),
        'js_output.ml': ('Js.log "test output"', True),
        'nested_output.ml': ('module M = struct let () = Js.log "test output" end', True),
    }
    paths = []
    expected = set()
    for name, (source, is_test) in snippets.items():
        path = tmp_path / name
        path.write_text(source)
        paths.append(path)
        if is_test:
            expected.add(path)
    assert classifier.test_entrypoints(tmp_path, sorted(paths)) == expected


@pytest.mark.parametrize('name,category', [
    ('belt_result_alias_test.ml', 'excluded_belt'),
    ('complex_test.ml', 'excluded_stdlib'),
    ('argv_test.ml', 'excluded_stdlib'),
    ('if_used_test.ml', 'excluded_stdlib'),
    ('test_unsupported_primitive.ml', 'marshal'),
    ('big_polyvar_test.ml', 'javascript_deriving'),
])
def test_audited_missed_exclusions(pinned_inventory, name, category):
    assert pinned_inventory[name]['status'] == 'skip'
    assert pinned_inventory[name]['reason_category'] == category


def test_excluded_scope_tables():
    import re
    table = (ROOT / 'docs/STDLIB_STATUS.md').read_text()
    excluded = set(re.findall(r'^\| (\w+) \|.*?\| unsupported \|', table, re.M))
    assert excluded == set(classifier.EXCLUDED_STDLIB) | {'Marshal'}
    for name in classifier.EXCLUDED_STDLIB:
        assert classifier.classify(f'open {name}')['reason_category'] == 'excluded_stdlib'
    assert classifier.classify('Domain.spawn f')['reason_category'] == 'effects'
    assert classifier.classify('let perform x = x')['status'] == 'applicable'


def test_scope_and_object_types(tmp_path):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    for name, source in {
        'local.ml': 'module Complex = struct let x = 1 end\nlet x = Complex.x',
        'types.ml': 'class type t = object method x : int end',
        'objects.ml': 'let make () = object method x = 1 end',
    }.items():
        (tree / name).write_text(source)
    entries = {Path(e['path']).name: e for e in classifier.inventory(tmp_path)}
    assert entries['local.ml']['status'] == 'applicable'
    assert entries['types.ml']['status'] == 'applicable'
    assert entries['objects.ml']['reason_category'] == 'excluded_stdlib'


def test_audit_document_and_specific_reasons():
    import hashlib
    import re
    readme = ROOT / 'tests/melange-suite/README.md'
    text = readme.read_text()
    assert 'SPDX-License-Identifier: MIT' in text
    for target in re.findall(r'\]\(([^)]+)\)', text):
        if not target.startswith(('https://', 'http://', '#')):
            assert (readme.parent / target.split('#')[0]).exists(), target
    document = tomllib.loads((ROOT / classifier.OUTPUT).read_text())
    documented = tomllib.loads(re.search(r'```toml\n(.*?)```', text, re.S)[1])
    assert documented['summary'] == document['summary']
    valid = {r[0] for r in classifier.RULES} | {'excluded_stdlib', 'excluded_belt'}
    for entry in document['files']:
        if entry['status'] == 'skip':
            assert entry['reason_category'] in valid
            assert re.search(r': .+\(line [1-9][0-9]*\)$', entry['reason'])
    base = 'b591ece7c7a8cc3ef17e8c645ea868ecc6a16042'
    before = tomllib.loads(subprocess.check_output(
        ['git', 'show', f'{base}:tests/melange-suite/classification.toml'],
        cwd=ROOT, text=True))
    current = {e['path']: e for e in document['files']}
    for status in ('applicable', 'skip'):
        sample = sorted((e for e in before['files'] if e['status'] == status),
                        key=lambda e: hashlib.sha256(e['path'].encode()).hexdigest())[:50]
        rows = [line for line in text.splitlines() if line.startswith('| [compiler/')
                and f') | {status} | ' in line]
        assert len(rows) == 50
        for row, entry in zip(rows, sample):
            assert f'[{entry["path"]}]' in row
            assert entry['reason'].replace('|', '&#124;') in row
            assert row.endswith(f'| {current[entry["path"]]["status"]} |')
