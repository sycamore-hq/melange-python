#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Classify the pinned M7 sources, not their current Python pass/fail results.

Paths are repository relative; [[files]] is the runner/auditor inventory.
Rules are ordered: the first exclusion supplies the primary reason. Helpers
retain support status even if their implementation needs a Python replacement.
No filename suffix is required for a test: unreferenced compile-only fixtures
remain applicable. Imported modules without standalone entrypoints are support.
Dependencies use the pinned toolchain ocamldep (on PATH via opam exec), in one
batch without preprocessing, so functor/local module scopes are resolved by OCaml.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import keyword
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('compiler/jscomp/test')
OUTPUT = Path('tests/melange-suite/classification.toml')
PIN = 'ddc1436070616766f45e5000b7822c7156c36515'


def lexical_code(source: str) -> tuple[str, dict[int, str]]:
    """Blank nested comments, strings and chars, preserving offsets/newlines.

    Remember literal locations separately so external primitive names remain
    visible to the FFI rule. Quoted strings inside comments cannot close them.
    """
    out = list(source)
    literals = {}
    i = 0
    depth = 0

    def blank(start, end):
        out[start:end] = ['\n' if c == '\n' else ' ' for c in source[start:end]]

    while i < len(source):
        if source.startswith('(*', i):
            blank(i, i + 2)
            depth += 1
            i += 2
            continue
        if depth and source.startswith('*)', i):
            blank(i, i + 2)
            depth -= 1
            i += 2
            continue
        quoted = re.match(r'\{([a-z_]*)\|', source[i:]) if source[i] == '{' else None
        if source[i] == '"' or quoted:
            start = i
            if quoted:
                endmark = '|' + quoted[1] + '}'
                end = source.find(endmark, i + len(quoted[0]))
                i = len(source) if end < 0 else end + len(endmark)
            else:
                i += 1
                while i < len(source):
                    if source[i] == '\\':
                        i += 2
                    elif source[i] == '"':
                        i += 1
                        break
                    else:
                        i += 1
            if not depth:
                literals[start] = source[start:i]
            blank(start, i)
            continue
        char = re.match(r"'(?:\\(?:[0-9]{3}|x[0-9a-fA-F]{2}|o[0-7]{3}|.)|[^'\\\n])'", source[i:]) if source[i] == "'" else None
        if char:
            blank(i, i + len(char[0]))
            i += len(char[0])
            continue
        if depth:
            blank(i, i + 1)
        i += 1
    return ''.join(out), literals


# Each category names an authorized scope exclusion, never an implementation gap.
RULES = [
    ('raw_javascript', r'\[\s*%%?\s*(?:mel\.)?raw\b', 'raw JavaScript extension'),
    ('promises', r'\bJs\s*\.\s*Promise\b', 'JavaScript promise API'),
    ('javascript_api', r'\b(?:Js|Dom|Node)\s*\.|\b(?:open|include)\s+(?:Js|Dom|Node)\b|\bmodule\s+[A-Z][\w\']*\s*=\s*(?:Js|Dom|Node)\b', 'JavaScript/DOM/Node API'),
    # Ppxlib also accepts the unqualified forms of mel.* extensions. These
    # handlers in compiler/ppx/melange_ppx.cppo.ml require the JS target.
    ('javascript_extension', r'\[\s*%%?\s*(?:mel\.)?(?:time|debugger|re|obj|external|node)\b', 'JavaScript-only PPX extension'),
    ('javascript_deriving', r'\[\s*@@?\s*deriving\b[^\]]*\bjsConverter\b', 'JavaScript converter derivation (generates JS FFI)'),
    ('javascript_ffi', r'\[\s*[@%]{1,3}\s*(?:mel\.(?!(?:module|send)\b(?!\.))[A-Za-z_][\w.]*|u\b)|##|#=', 'JavaScript FFI syntax'),
    ('effects', r'\b(?:Effect|Thread|Condition)\s*\.|\b(?:open|include)\s+(?:Effect|Thread|Condition)\b|\beffect\s+[A-Z]', 'effects or concurrency outside M7'),
    ('marshal', r'\bMarshal\b', 'Marshal outside M7'),
    ('unix', r'\bUnix\b', 'Unix outside M7'),
    ('str', r'\bStr\s*\.', 'Str outside M7'),
    ('react', r'\[\s*@{1,3}\s*(?:react\.component|JSX)\b', 'React/JSX dependency'),
    ('recursive_modules', r'\bmodule\s+rec\b', 'recursive modules unsupported (docs/unsupported.md)'),
]
# The explicit M5/M6 scope, not a list of currently failing test cases.
EXCLUDED_STDLIB = (
    'Arg Callback CamlinternalMod CamlinternalOO Complex Digest Dynarray '
    'Ephemeron Filename Gc Iarray In_channel Lexing Obj Oo Out_channel '
    'Parsing Pqueue Repr Scanf Type Weak'
).split()
BELT_MODULES = {'Id', 'Array', 'List', 'Option', 'Int', 'Float', 'Range',
                'SortArray', 'SortArrayInt', 'SortArrayString'}
HARNESS = {'mt.ml', 'mt_global.ml'}


def module_imports(code: str, literals: dict[int, str]):
    """Retain module attribute payloads; a second string is a JS binding hint.

    Reinsert literals into the blanked lexical slice so evidence preserves the
    actual tuple, including punctuation. Only the first string names an import.
    """
    for match in re.finditer(r'\[\s*@@?\s*(mel|bs|py)\.module\b(?!\.)', code):
        end = code.find(']', match.end())
        payload = [(p, v) for p, v in literals.items() if match.end() <= p < end]
        raw = list(code[match.end():end])
        for pos, literal in payload:
            offset = pos - match.end()
            raw[offset:offset + len(literal)] = literal
        value = payload[0][1].strip('"') if payload else None
        yield match, ''.join(raw).strip(), value, len(payload)


# These categories require a resolved external module, not merely its spelling.
MODULE_CATEGORIES = {
    'promises': {'Js'}, 'javascript_api': {'Js', 'Dom', 'Node'},
    'effects': {'Effect', 'Thread', 'Condition'}, 'marshal': {'Marshal'},
    'unix': {'Unix'}, 'str': {'Str'},
}


def module_root(name):
    parts = name.split('.')
    return parts[1] if parts[0] == 'Stdlib' and len(parts) > 1 else parts[0]


def source_references(source):
    result = subprocess.run(
        ['ocaml', '-noinit', '-I', '+compiler-libs', 'ocamlcommon.cma',
         str(ROOT / 'scripts/melange_test_entrypoints.ml'), '--source-references'],
        input=source, capture_output=True, text=True, check=True)
    return [(int(line), name) for _, line, name in
            (row.split('\t') for row in result.stdout.splitlines())]


def exclusion(code: str, literals: dict[int, str], *, object_line=0, free_units=None, references=None):
    for category, pattern, explanation in RULES:
        for match in re.finditer(pattern, code):
            line = code.count(chr(10), 0, match.start()) + 1
            if (references is not None and category in MODULE_CATEGORIES
                    and not re.match(r'effect\s', match[0])
                    and not any(loc == line and module_root(name) in MODULE_CATEGORIES[category]
                                for loc, name in references)):
                continue
            return category, f'{explanation}: {match[0]!r} (line {line})'
    if references is not None:
        for line, name in references:
            parts = name.split('.')
            category = None
            if module_root(name) in {'React', 'ReasonReact'}:
                return 'react', f'Resolved React/JSX dependency: {name!r} (line {line})'
            if parts[0] == 'Domain' and len(parts) > 1 and parts[1] in {'spawn', 'join'}:
                category = 'effects'
            elif parts[0] == 'Belt' and len(parts) > 1 and parts[1] not in BELT_MODULES:
                category = 'excluded_belt'
            elif parts[0].startswith('Belt_') and parts[0][5:] not in BELT_MODULES:
                category = 'excluded_belt'
            elif parts[0].startswith('Caml_'):
                stem = parts[0][0].lower() + parts[0][1:]
                dependency = ROOT / 'compiler/jscomp/runtime' / (stem + '.ml')
                if dependency.exists():
                    return 'javascript_runtime', f'Upstream JS runtime dependency {dependency.relative_to(ROOT)}: {name!r} (line {line})'
            if category:
                return category, f'Resolved out-of-scope API: {name!r} (line {line})'
    # Supported alias attributes are not evidence of JS dependence. Check their
    # module payload independently; unknown valid Python module names remain
    # applicable (execution/embedding supplies dependencies, as for py.module).
    for match, payload, value, count in module_imports(code, literals):
        if match[1] == 'py':
            continue
        line = code.count(chr(10), 0, match.start()) + 1
        if count != 1 or match[1] == 'bs':
            return 'javascript_module', f'Unsupported {match[1]}.module payload: {payload!r} (line {line})'
        valid = value and all(part.isidentifier() and not keyword.iskeyword(part) for part in value.split('.'))
        if not valid or value in {'react', 'react-dom', 'fs', 'path', 'util', 'child_process'}:
            return 'javascript_module', f'JS/npm or unsupported module import: {payload!r} (line {line})'
    # Keep qualified calls, opens and aliases visible, but not constructors.
    for category, pattern, explanation in [
        ('excluded_stdlib', r'\b(?:' + '|'.join(EXCLUDED_STDLIB) + r')\s*\.|\b(?:open|include)\s+(?:' + '|'.join(EXCLUDED_STDLIB) + r')\b|\bmodule\s+[A-Z][\w\']*\s*=\s*(?:' + '|'.join(EXCLUDED_STDLIB) + r')\b',
         'Stdlib module outside selected M5 scope (docs/STDLIB_STATUS.md)'),
    ]:
        for match in re.finditer(pattern, code):
            unit = re.search(r'(?:' + '|'.join(EXCLUDED_STDLIB) + r')\b', match[0])[0]
            line = code.count(chr(10), 0, match.start()) + 1
            resolved = references is None or any(loc == line and module_root(name) == unit for loc, name in references)
            if resolved and (free_units is None or unit in free_units):
                return category, f'{explanation}: {match[0]!r} (line {code.count(chr(10), 0, match.start()) + 1})'
    if object_line:
        return 'excluded_stdlib', f'OCaml object runtime CamlinternalOO outside M5 scope: object/class declaration (line {object_line})'
    for match in re.finditer(r'\bBelt\s*\.\s*([A-Z][\w]*)|\bBelt_([A-Z][\w]*)', code):
        unit = 'Belt' if match[1] else 'Belt_' + match[2]
        if references is None and (free_units is None or unit in free_units) and (match[1] or match[2]) not in BELT_MODULES:
            return 'excluded_belt', f'Belt module outside selected M6 scope: {match[0]!r} (line {code.count(chr(10), 0, match.start()) + 1})'
    # OCaml built-in/runtime primitives are not JS FFI merely because external
    # syntax was used. Unadorned named globals in this upstream suite are JS.
    for match in re.finditer(r'\bexternal\b[^=]*=', code):
        start = match.end()
        literal = next(((p, v) for p, v in literals.items() if p >= start), None)
        if literal and not code[start:literal[0]].strip():
            value = literal[1].strip('"')
            if re.match(r'caml_(?:input_value|output_value|marshal|unmarshal)', value):
                return 'marshal', f'Marshal runtime primitive outside M7: {literal[1]} (line {code.count(chr(10), 0, match.start()) + 1})'
            declaration_end = re.search(r'(?<![\w.])(?:external|let|type|module)\b', code[literal[0]:])
            end = literal[0] + declaration_end.start() if declaration_end else len(code)
            if re.search(r'\[\s*@@?\s*(?:mel\.(?:module|send)|py\.(?:module|send|get|set|scope))\b', code[literal[0]:end]):
                continue
            if (not value.startswith(('%', 'caml_'))) or value.startswith(('%bs', '%mel', '#')):
                return 'javascript_ffi', f'JavaScript external binding: {literal[1]} (line {code.count(chr(10), 0, match.start()) + 1})'
    return None


def classify(source: str, *, support: bool = False, object_line=0, free_units=None, references=None) -> dict:
    code, literals = lexical_code(source)
    if references is None and (re.search(r'\b(?:React|ReasonReact|Belt(?:_\w+)?)\b', code)
            or any(re.search(pattern, code) for category, pattern, _ in RULES
                   if category in MODULE_CATEGORIES)
            or any(re.search(r'\b' + name + r'\b', code) for name in EXCLUDED_STDLIB)):
        references = source_references(source)
    found = exclusion(code, literals, object_line=object_line, free_units=free_units, references=references)
    if support:
        detail = f'; implementation contains {found[1]}' if found else ''
        return dict(status='support', reason_category='support_module',
                    reason='Imported helper or Mt harness; no standalone test entrypoint' + detail)
    if found:
        return dict(status='skip', reason_category=found[0], reason=found[1])
    return dict(status='applicable', reason_category='portable_ocaml',
                reason='OCaml test/compile fixture; no authorized M7 exclusion matched')


def dependencies(root: Path, paths: list[Path], *, free_units=None) -> dict[Path, list[Path]]:
    """Use OCaml's parser for free unit references, including functor arguments.

    One subprocess per inventory avoids startup overhead per file. No PPX is
    run: source exclusions still inspect the original syntax. Fail closed on
    parser errors rather than silently substituting incomplete dependencies.
    """
    modules = {p.stem[0].upper() + p.stem[1:]: p for p in paths}
    result = subprocess.run(
        ['ocamldep', '-modules', '-one-line',
         *(p.relative_to(root).as_posix() for p in paths)],
        cwd=root, capture_output=True, text=True, check=True)
    imports = {}
    for line in result.stdout.splitlines():
        filename, names = line.split(':', 1)
        p = root / filename
        if p in imports:
            raise ValueError(f'Duplicate ocamldep output: {filename}')
        if free_units is not None:
            free_units[p] = set(names.split())
        imports[p] = sorted({modules[m] for m in names.split()
                             if m in modules and modules[m] != p})
    if set(imports) != set(paths):
        raise ValueError('ocamldep output does not cover the source inventory')
    return imports


def test_entrypoints(root: Path, paths: list[Path]) -> set[Path]:
    """Inspect executed AST initializers, skipping function/callback bodies.

    Parser declarations, wildcard bindings and unit initializers are not test
    evidence themselves. Use compiler-libs from the same pinned toolchain as
    ocamldep; one interpreter invocation analyzes the imported modules.
    """
    result = subprocess.run(
        ['ocaml', '-noinit', '-I', '+compiler-libs', 'ocamlcommon.cma',
         str(ROOT / 'scripts/melange_test_entrypoints.ml'),
         *(p.relative_to(root).as_posix() for p in paths)],
        cwd=root, capture_output=True, text=True, check=True)
    answers = {}
    for line in result.stdout.splitlines():
        filename, answer = line.split('\t')
        if answer not in {'true', 'false'} or root / filename in answers:
            raise ValueError(f'Invalid entrypoint analysis: {line}')
        answers[root / filename] = answer == 'true'
    if set(answers) != set(paths):
        raise ValueError('Entrypoint analysis does not cover imported modules')
    return {p for p, answer in answers.items() if answer}


def inventory(root: Path = ROOT) -> list[dict]:
    paths = sorted((root / SOURCE).rglob('*.ml'))
    if not paths:
        raise ValueError(f'No .ml sources in {root / SOURCE}')
    sources = {p: p.read_text() for p in paths}
    codes = {p: lexical_code(s)[0] for p, s in sources.items()}
    free_units = {}
    deps = dependencies(root, paths, free_units=free_units)
    result = subprocess.run(
        ['ocaml', '-noinit', '-I', '+compiler-libs', 'ocamlcommon.cma',
         str(ROOT / 'scripts/melange_test_entrypoints.ml'), '--objects',
         *(p.relative_to(root).as_posix() for p in paths)],
        cwd=root, capture_output=True, text=True, check=True)
    object_lines = {root / name: int(line) for name, line in
                    (row.split('\t') for row in result.stdout.splitlines())}
    if set(object_lines) != set(paths):
        raise ValueError('Object-runtime analysis does not cover inventory')
    result = subprocess.run(
        ['ocaml', '-noinit', '-I', '+compiler-libs', 'ocamlcommon.cma',
         str(ROOT / 'scripts/melange_test_entrypoints.ml'), '--references',
         *(p.relative_to(root).as_posix() for p in paths)],
        cwd=root, capture_output=True, text=True, check=True)
    references = {p: [] for p in paths}
    for row in result.stdout.splitlines():
        name, line, reference = row.split('\t')
        references[root / name].append((int(line), reference))
    imported = {d for values in deps.values() for d in values}
    standalone = test_entrypoints(root, sorted(imported)) if imported else set()
    entries = []
    for p in paths:
        support = p.name in HARNESS or (p in imported and p not in standalone)
        entry = dict(path=p.relative_to(root).as_posix(), **classify(sources[p], support=support, object_line=object_lines[p], free_units=free_units[p], references=references[p]))
        runtime_deps = set()
        for _, reference in references[p]:
            unit = reference.split('.')[0]
            if unit.startswith('Caml_') and unit in free_units[p]:
                dependency = Path('compiler/jscomp/runtime') / (unit[0].lower() + unit[1:] + '.ml')
                if (ROOT / dependency).is_file():
                    runtime_deps.add(dependency.as_posix())
        if runtime_deps:
            entry['runtime_deps'] = sorted(runtime_deps)
        code, literals = lexical_code(sources[p])
        foreign = []
        for _, _, module, _ in module_imports(code, literals):
            if module:
                foreign.append(module)
        if foreign:
            entry['foreign_modules'] = sorted(set(foreign))
        if deps[p]:
            entry['support_deps'] = [d.relative_to(root).as_posix() for d in deps[p]]
        entries.append(entry)
    # Follow source exclusions through imports, including helpers. Mt is
    # replaced by the Python harness (M6), so its Node implementation is exempt.
    blocked = {p: exclusion(codes[p], lexical_code(sources[p])[1], object_line=object_lines[p], free_units=free_units[p], references=references[p]) for p in paths}
    blocked = {p: reason for p, reason in blocked.items() if reason and p.name not in HARNESS}
    changed = True
    while changed:
        changed = False
        for p in paths:
            if p in blocked or p.name in HARNESS:
                continue
            dependency = next((d for d in deps[p] if d in blocked), None)
            if dependency is not None:
                category, reason = blocked[dependency]
                blocked[p] = (category, f'dependency {dependency.relative_to(root).as_posix()}: {reason}')
                changed = True
    for p, entry in zip(paths, entries):
        if entry['status'] == 'applicable' and p in blocked:
            entry.update(status='skip', reason_category=blocked[p][0], reason=blocked[p][1])
    return entries


def render(entries: list[dict]) -> str:
    counts = Counter(e['status'] for e in entries)
    reasons = Counter(e['reason_category'] for e in entries if e['status'] == 'skip')
    lines = ['# SPDX-License-Identifier: MIT', '# Generated by scripts/classify_melange_tests.py; do not edit.',
             '# Paths are repository relative. Support files are excluded from test_total.',
             '', '[metadata]', 'schema_version = 1', f'upstream_commit = "{PIN}"',
             f'source_directory = "{SOURCE}"', '', '[summary]', f'total = {len(entries)}',
             f'test_total = {counts["applicable"] + counts["skip"]}']
    lines += [f'{s} = {counts[s]}' for s in ('applicable', 'skip', 'support')]
    lines += ['', '[summary.skip_by_reason]'] + [f'{k} = {v}' for k, v in sorted(reasons.items())]
    for entry in entries:
        lines += ['', '[[files]]']
        lines += [f'{key} = {json.dumps(value, ensure_ascii=True)}' for key, value in entry.items()]
    return '\n'.join(lines) + '\n'


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / OUTPUT)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    expected = render(inventory()).encode()
    if args.check:
        if not args.output.exists() or args.output.read_bytes() != expected:
            print(f'{args.output}: classification drift; regenerate with {Path(__file__).name}')
            return 1
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(expected)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
