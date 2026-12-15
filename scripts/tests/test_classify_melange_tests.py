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
    ('open Js', 'javascript_api', 'Js'),
    ('let x = [%raw {| Unix |}]', 'raw_javascript', '[%raw'),
    ('[%%mel.raw "x"]', 'raw_javascript', '[%%mel.raw'),
    ('external f : int -> int = "f" [@@mel.variadic]', 'javascript_ffi', '[@@mel.variadic'),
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
    valid = {r[0] for r in classifier.RULES} | {'excluded_stdlib', 'excluded_belt', 'javascript_runtime', 'javascript_module'}
    for entry in document['files']:
        if entry['status'] == 'skip':
            assert entry['reason_category'] in valid
            assert re.search(r': .+\(line [1-9][0-9]*\)$', entry['reason'])
    import json
    before = json.loads((readme.parent / 'audit-sample.json').read_text())
    assert before['base_commit'] == 'b591ece7c7a8cc3ef17e8c645ea868ecc6a16042'
    assert len(before['files']) == 100
    assert len({e['path'] for e in before['files']}) == 100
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


@pytest.mark.parametrize('name,category', [
    ('gpr_2863_test.ml', 'excluded_belt'),
    ('gpr_4265_test.ml', 'excluded_belt'),
    ('int64_test.ml', 'javascript_runtime'),
    ('string_runtime_test.ml', 'javascript_runtime'),
])
def test_round2_pinned_exclusions(pinned_inventory, name, category):
    entry = pinned_inventory[name]
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == category
    if category == 'javascript_runtime':
        assert 'compiler/jscomp/runtime/caml_' in entry['reason']


def test_round2_pinned_alias_evidence(pinned_inventory):
    assert pinned_inventory['block_alias_test.ml']['status'] == 'applicable'
    assert not pinned_inventory['block_alias_test.ml'].get('runtime_deps')
    assert pinned_inventory['string_runtime_test.ml']['runtime_deps'] == [
        'compiler/jscomp/runtime/caml_bytes.ml',
        'compiler/jscomp/runtime/caml_string.ml',
    ]
    assert pinned_inventory['test_ari.ml']['status'] == 'applicable'
    assert pinned_inventory['test_ari.ml']['foreign_modules'] == ['U', 'VV']
    entry = pinned_inventory['demo_page.ml']
    assert entry['status'] == 'skip'
    assert 'mel.send' not in entry['reason']
    assert 'mel.obj' in entry['reason']


@pytest.mark.parametrize('attribute', ['mel.send', 'mel.module "math"',
                                      'py.get', 'py.set', 'py.scope "service"'])
def test_supported_ffi_attributes(attribute):
    assert classifier.classify(f'external f : int -> int = "f" [@@{attribute}]')['status'] == 'applicable'


@pytest.mark.parametrize('attribute', ['mel.get', 'mel.set', 'mel.scope "Math"',
                                      'mel.send.pipe', 'mel.variadic', 'mel.obj'])
def test_rejected_ffi_attributes(attribute):
    assert classifier.classify(f'external f : int -> int = "f" [@@{attribute}]')['status'] == 'skip'


def test_resolved_open_alias_and_shadowing(tmp_path):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    sources = {
        'opened.ml': ('open Domain\nlet x = spawn f', 'skip'),
        'local_open.ml': ('let x = Domain.(spawn f)', 'skip'),
        'alias.ml': ('module D = Domain\nlet x = D.spawn f', 'skip'),
        'value_shadow.ml': ('open Domain\nlet spawn f = f ()\nlet x = spawn f', 'applicable'),
        'param_shadow.ml': ('open Domain\nlet apply spawn f = spawn f', 'applicable'),
        'shadow.ml': ('module Domain = struct let spawn f = f () end\nlet x = Domain.spawn f', 'applicable'),
        'sequential.ml': ('let x = Domain.DLS.new_key f\nlet m = Mutex.create ()', 'applicable'),
        'belt_open.ml': ('open Belt\nlet x = MutableSet.Int.make ()', 'skip'),
        'belt_alias.ml': ('module B = Belt\nlet x = B.(MutableMap.Int.make ())', 'skip'),
        'belt_shadow.ml': ('module Belt = struct module MutableSet = struct let x = 1 end end\nopen Belt\nlet x = MutableSet.x', 'applicable'),
        'collection_shadow.ml': ('open Belt\nmodule MutableSet = struct let x = 1 end\nlet x = MutableSet.x', 'applicable'),
        'runtime_shadow.ml': ('module Caml_obj = struct let x = 1 end\nlet x = Caml_obj.x', 'applicable'),
    }
    for name, (source, _) in sources.items():
        (tree / name).write_text(source)
    entries = {Path(e['path']).name: e for e in classifier.inventory(tmp_path)}
    for name, (_, status) in sources.items():
        assert entries[name]['status'] == status, entries[name]


def test_audit_without_historical_git_object(tmp_path, monkeypatch):
    import shutil
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    base = 'b591ece7c7a8cc3ef17e8c645ea868ecc6a16042'
    assert subprocess.run(['git', '-C', str(tmp_path), 'cat-file', '-e', base],
                          capture_output=True).returncode != 0
    for directory in ('scripts', 'compiler', 'docs', 'belt-py'):
        (tmp_path / directory).symlink_to(ROOT / directory, target_is_directory=True)
    destination = tmp_path / 'tests/melange-suite'
    destination.mkdir(parents=True)
    for name in ('README.md', 'classification.toml', 'audit-sample.json'):
        shutil.copyfile(ROOT / 'tests/melange-suite' / name, destination / name)
    monkeypatch.setattr(sys.modules[__name__], 'ROOT', tmp_path)
    test_audit_document_and_specific_reasons()


@pytest.mark.parametrize('module', ['react', 'react-dom', 'fs', '@scope/pkg', './helper'])
def test_js_module_requirements(module):
    entry = classifier.classify(f'external f : int -> int = "f" [@@mel.module "{module}"]')
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == 'javascript_module'


@pytest.mark.parametrize('module', ['math', 'os.path', 'U', 'VV'])
def test_valid_python_module_requirements(module):
    assert classifier.classify(f'external f : int -> int = "f" [@@mel.module "{module}"]')['status'] == 'applicable'


def test_pinned_module_binding_hints(pinned_inventory):
    entry = pinned_inventory['js_val.ml']
    assert entry['reason_category'] == 'javascript_module'
    assert '"x", "U"' in entry['reason']
    assert '(line 7)' in entry['reason']
    assert entry['foreign_modules'] == ['x']
    # Cover every module attribute in the pin, including multi-string forms.
    for item in pinned_inventory.values():
        code, literals = classifier.lexical_code((ROOT / item['path']).read_text())
        imports = list(classifier.module_imports(code, literals))
        expected = sorted({module for _, _, module, _ in imports if module})
        assert item.get('foreign_modules', []) == expected


@pytest.mark.parametrize('prefix', ['mel', 'bs'])
def test_module_payload_preserves_binding_hint(prefix, tmp_path):
    source = f'external value : int = "value" [@@{prefix}.module "package", "BindingHint"]'
    entry = classifier.classify(source)
    assert entry['reason_category'] == 'javascript_module'
    assert '"package", "BindingHint"' in entry['reason']
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'case.ml').write_text(source)
    assert classifier.inventory(tmp_path)[0]['foreign_modules'] == ['package']


def test_binding_and_open_order(tmp_path):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    local_value = 'let spawn () = 0\n'
    call = 'let worker : int Domain.t = spawn (fun () -> 1)'
    sources = {
        'domain_open_after.ml': (local_value + 'open Domain\n' + call, 'skip'),
        'domain_value_after.ml': ('open Domain\n' + local_value + 'let x = spawn ()', 'applicable'),
        'domain_local_open_after.ml': (local_value + 'let x = Domain.(spawn (fun () -> 1))', 'skip'),
        'domain_param_before_open.ml': ('let f spawn = Domain.(spawn (fun () -> 1))', 'skip'),
    }
    for family in ('MutableQueue', 'MutableStack'):
        local = f'module {family} = struct let make () = 0 end\n'
        use = f'let create () = {family}.make ()'
        sources[family.lower() + '_before.ml'] = (local + 'open Belt\n' + use, 'skip')
        sources[family.lower() + '_after.ml'] = ('open Belt\n' + local + use, 'applicable')
    for name, (source, _) in sources.items():
        (tree / name).write_text(source)
    entries = {Path(e['path']).name: e for e in classifier.inventory(tmp_path)}
    for name, (_, status) in sources.items():
        assert entries[name]['status'] == status, entries[name]


def test_all_upstream_belt_exports_under_open(tmp_path):
    import re
    upstream, _ = classifier.lexical_code((ROOT / 'compiler/belt/belt.ml').read_text())
    exports = re.findall(r'\bmodule\s+(\w+)\s*=\s*Belt_\w+', upstream)
    assert len(exports) == 17
    assert {'MutableQueue', 'MutableStack'} <= set(exports)
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    for name in exports:
        (tree / (name.lower() + '.ml')).write_text(
            f'open Belt\nlet create () = {name}.make ()')
    entries = {Path(e['path']).stem: e for e in classifier.inventory(tmp_path)}
    for name in exports:
        expected = 'applicable' if name in classifier.BELT_MODULES else 'skip'
        assert entries[name.lower()]['status'] == expected, entries[name.lower()]


def test_pinned_local_react_component_evidence(pinned_inventory, tmp_path):
    entry = pinned_inventory['gpr_3519_jsx_test.ml']
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == 'react'
    assert "'[@@react.component' (line 9)" in entry['reason']
    source = (ROOT / entry['path']).read_text()
    import re
    portable = re.sub(r'\[@@react\.component\s*\]', '', source)
    assert classifier.classify(portable)['status'] == 'applicable'
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'case.ml').write_text(portable)
    assert classifier.inventory(tmp_path)[0]['status'] == 'applicable'


@pytest.mark.parametrize('module', [
    'React', 'ReasonReact', 'Js', 'Dom', 'Node', 'Unix', 'Marshal',
    'Effect', 'Thread', 'Condition', 'Str', 'Complex', 'Belt',
])
def test_local_module_names_are_portable(module, tmp_path):
    source = (f'module {module} = struct let x = 1 end\n'
              f'module Alias = {module}\nlet answer = {module}.x + Alias.x')
    assert classifier.classify(source)['status'] == 'applicable'
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'case.ml').write_text(source)
    assert classifier.inventory(tmp_path)[0]['status'] == 'applicable'


@pytest.mark.parametrize('attribute', ['[@react.component]', '[@@react.component]',
                                      '[@@@react.component]', '[@JSX]', '[@@JSX]'])
def test_react_attributes_are_independent_exclusions(attribute):
    entry = classifier.classify('module React = struct let x = 1 end\nlet y = 1 ' + attribute)
    assert entry['reason_category'] == 'react'
    assert attribute[:-1] in entry['reason']
    assert '(line 2)' in entry['reason']


def test_module_evidence_physical_lines_and_constructors(pinned_inventory, tmp_path):
    # Bundle #line directives must not hide actual references or shift evidence
    # to the original (rather than inventory) source line.
    assert pinned_inventory['acyc/x.ml']['reason_category'] == 'javascript_api'
    assert '(line 33)' in pinned_inventory['acyc/x.ml']['reason']
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'directive.ml').write_text('# 900 "original.ml"\nlet log x = Js.log x')
    (tree / 'constructor.ml').write_text('let fail x = raise (Arg.Bad x)')
    (tree / 'local_constructor.ml').write_text('type t = React | Marshal | Unix\nlet x = React')
    entries = {Path(e['path']).stem: e for e in classifier.inventory(tmp_path)}
    assert entries['directive']['reason'].endswith('(line 2)')
    assert entries['constructor']['reason_category'] == 'excluded_stdlib'
    assert entries['local_constructor']['status'] == 'applicable'


@pytest.mark.parametrize('module,alias,member,category', [
    ('Js', 'J', 'log', 'javascript_api'),
    ('Complex', 'C', 'zero', 'excluded_stdlib'),
])
@pytest.mark.parametrize('separator,line', [(' = ', 1), (' =\n  ', 2)])
def test_module_alias_evidence_comes_from_ast(tmp_path, module, alias, member, category, separator, line):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'case.ml').write_text(f'module {alias}{separator}{module}\nlet value = {alias}.{member}')
    entry = classifier.inventory(tmp_path)[0]
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == category
    assert repr(module) in entry['reason']
    assert entry['reason'].endswith(f'(line {line})')


@pytest.mark.parametrize('module,member,category', [
    ('Js', 'log', 'javascript_api'),
    ('Complex', 'zero', 'excluded_stdlib'),
])
def test_multiline_projection_evidence(tmp_path, module, member, category):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'case.ml').write_text(f'let value = {module}\n  .{member}')
    entry = classifier.inventory(tmp_path)[0]
    assert entry['reason_category'] == category
    assert repr(f'{module}.{member}') in entry['reason']
    assert entry['reason'].endswith('(line 1)')


@pytest.mark.parametrize('body', [
    'let answer (module React : S) = React.x',
    'let answer package = match package with (module React : S) -> React.x',
    'let answer package = let (module React : S) = package in React.x',
    'let answer package = let module React = (val package : S) in React.x',
    'let answer () = let module React = struct let x = 1 end in React.x',
    'module F (React : S) = struct let answer = React.x end',
])
def test_local_module_binding_forms(tmp_path, body):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    source = 'module type S = sig val x : int end\n' + body
    (tree / 'case.ml').write_text(source)
    assert classifier.inventory(tmp_path)[0]['status'] == 'applicable'
    assert classifier.classify(source)['status'] == 'applicable'


@pytest.mark.parametrize('source', [
    'module type React = sig val x : int end\nmodule F (X : React) = struct let x = X.x end',
    'module type React = sig end\nmodule type Other = React',
    'module type T = sig module type React = sig end module X : React end',
    'module type S = sig module type React end\nmodule type React = sig end\n'
    'module type T = S with module type React = React',
    'module type S = sig module type React end\nmodule type React = sig end\n'
    'module type T = S with module type React := React',
    'module type T = sig module React : sig type t end module Alias = React end',
    'module type F = functor (React : sig type t end) -> sig val x : React.t end',
    'module type Parent = sig module React : sig module type T end end\n'
    'module type Leaf = sig end\nmodule type Result = Parent with module type React.T = Leaf',
])
def test_module_type_namespace_is_separate(tmp_path, source):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'case.ml').write_text(source)
    assert classifier.inventory(tmp_path)[0]['status'] == 'applicable'


@pytest.mark.parametrize('source,category', [
    ('module type React = sig end\nlet x = React.x', 'react'),
    ('module type T = React.S', 'react'),
    ('module type T = sig module Alias = React end', 'react'),
    ('module type S = sig module type React end\nmodule type T = S with module type React = Js.S', 'javascript_api'),
    ('module type S = sig val x : int end\nlet answer package =\n'
     'let x = (match package with (module React : S) -> React.x) in React.x', 'react'),
])
def test_module_namespace_references_remain_external(tmp_path, source, category):
    tree = tmp_path / classifier.SOURCE
    tree.mkdir(parents=True)
    (tree / 'case.ml').write_text(source)
    entry = classifier.inventory(tmp_path)[0]
    assert entry['status'] == 'skip'
    assert entry['reason_category'] == category
