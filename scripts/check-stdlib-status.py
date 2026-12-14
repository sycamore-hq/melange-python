#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate the pinned upstream module inventory and final M5 import set."""
from collections import Counter
from pathlib import Path
import argparse
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('compiler/jscomp/stdlib')
STATUSES = {'unsupported', 'compiled'}
ISSUES = {801, *range(803, 818)}
EXCLUSIONS = {'Unix', 'Str', 'Dynlink', 'Thread', 'Condition', 'Semaphore', 'Effect'}
REQUIRED = set('Stdlib Lazy CamlinternalLazy Atomic CamlinternalAtomic Fun Bool Char Uchar Int Float Option Result Either Unit Pair Seq List Array String Bytes Buffer Hashtbl Map Set Queue Stack Random CamlinternalFormatBasics CamlinternalFormat Printf Format'.split())


def discover(root):
    modules = {}
    for path in sorted((root / SOURCE).iterdir()):
        if path.is_file() and path.suffix in {'.ml', '.mli'}:
            # Dune materializes preprocessed siblings beside pinned .cppo sources.
            if path.with_suffix('.cppo' + path.suffix).is_file():
                continue
            stem = path.name.split('.')[0]
            name = stem[0].upper() + stem[1:]
            modules.setdefault(name, set()).add(path.name)
    if not modules:
        raise ValueError('empty source directory')
    return modules


def table(document, heading, width):
    try:
        section = document.split(heading + '\n', 1)[1].split('\n## ', 1)[0]
    except IndexError:
        raise ValueError(f'missing section: {heading}') from None
    rows = []
    for line in section.splitlines():
        if '|' not in line:
            continue
        if not line.startswith('|') or not line.endswith('|'):
            raise ValueError(f'noncanonical table row: {line}')
        cells = [cell.strip() for cell in line.strip('|').split('|')]
        if cells[0] in {'Module', 'Library', '---'}:
            continue
        if len(cells) != width:
            raise ValueError(f'malformed row: {line}')
        rows.append(cells)
    return rows


def compiled_modules(root, document):
    modules = discover(root)
    rows = table(document, '## Source modules', 6)
    counts = Counter(row[0] for row in rows)
    if set(counts) != set(modules) or any(n != 1 for n in counts.values()):
        raise ValueError(f'module coverage: missing={set(modules)-set(counts)}, '
                         f'unknown={set(counts)-set(modules)}, '
                         f'duplicates={[m for m,n in counts.items() if n != 1]}')
    for name, sources, status, issue, exit_check, reason in rows:
        if status not in STATUSES:
            raise ValueError(f'{name}: invalid status')
        check_issue(issue, name)
        if not re.search(rf"^{re.escape(issue)}: https://linear.app/scull7/issue/{issue[1:-1]}$", document, re.M):
            raise ValueError(f"{name}: missing Linear link definition")
        if not reason.strip(' `-'):
            raise ValueError(f'{name}: missing reason')
        if exit_check not in {'yes', 'no'} or (exit_check == 'yes') != (status == 'compiled'):
            raise ValueError(f'{name}: invalid M5 exit selection')
        if name in REQUIRED and exit_check != 'yes':
            raise ValueError(f'{name}: required M5 exit module omitted')
        expected = {f'../{SOURCE}/{file}' for file in modules[name]}
        targets = re.findall(r'\]\(([^)]+)\)', sources)
        if set(targets) != expected or len(targets) != len(expected):
            raise ValueError(f'{name}: source files differ from disk')
    return sorted(row[0] for row in rows if row[2] == 'compiled')


def validate(root, document):
    compiled_modules(root, document)
    rows = table(document, '## Source modules', 6)
    excluded = table(document, '## Libraries absent from the selected directory', 4)
    if Counter(row[0] for row in excluded) != Counter(EXCLUSIONS):
        raise ValueError('missing/duplicate/unknown out-of-tree exclusion')
    for name, status, issue, reason in excluded:
        check_issue(issue, name)
        if not re.search(rf"^{re.escape(issue)}: https://linear.app/scull7/issue/{issue[1:-1]}$", document, re.M):
            raise ValueError(f"{name}: missing Linear link definition")
        if status != 'unsupported' or not reason.strip(' `-'):
            raise ValueError(f'{name}: missing unsupported reason/status')
    by_name = {row[0]: row for row in rows}
    if by_name['Marshal'][2] != 'unsupported':
        raise ValueError('Marshal: release exclusion required')
    if by_name['Domain'][2] not in {'unsupported', 'stub', 'compiled'}:
        raise ValueError('Domain: unsupported/stub limits required')
    for target in re.findall(r'\]\(([^)]+)\)', document):
        if '://' not in target and not (root / 'docs' / target.split('#')[0]).exists():
            raise ValueError(f'broken relative link: {target}')
    return len(rows)


def check_issue(issue, name):
    match = re.fullmatch(r'\[NAT-(\d+)\]', issue)
    if not match or int(match[1]) not in ISSUES:
        raise ValueError(f'{name}: invalid controlling issue')


def check_outputs(modules, dist):
    outputs = {path.stem for path in dist.glob('*.py') if path.name != '__init__.py'}
    if outputs != set(modules):
        raise ValueError(f'compiled outputs: missing={sorted(set(modules)-outputs)}, '
                         f'unexpected={sorted(outputs-set(modules))}')


def verify_imports(modules, dist):
    """Check fresh interpreters and both deterministic orders without ambient paths."""
    check_outputs(modules, dist)
    code = """
import importlib
from pathlib import Path
import sys
import types
sys.path.insert(0, sys.argv[1])
for name in sys.argv[2:]:
    module = importlib.import_module(name)
    assert isinstance(module, types.ModuleType), name
    assert Path(module.__file__).resolve() == (Path(sys.argv[1]) / (name + '.py')).resolve(), name
    exports = getattr(module, '__all__', [])
    if hasattr(module, '__melange_compiled__'):
        from melange_runtime.caml_exceptions import COMPILED_MODULE_MARKER
        assert module.__melange_compiled__ is COMPILED_MODULE_MARKER, name
    else:
        assert exports, name + ': empty stub'
    for export in exports:
        getattr(module, export)
    assert any(not key.startswith('__') for key in vars(module)), name + ': empty stub'
"""
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    for names in [[name] for name in modules] + [modules, list(reversed(modules))]:
        run = subprocess.run([sys.executable, '-I', '-B', '-c', code,
                              str(dist.resolve()), *names], env=env,
                             text=True, capture_output=True)
        if run.returncode or run.stderr or run.stdout:
            raise ValueError(f'import {names}: exit={run.returncode} '
                             f'stdout={run.stdout!r} stderr={run.stderr!r}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--imports', action='store_true', help='print sorted compiled units')
    parser.add_argument('--dist', type=Path, help='require exact compiled Python output coverage')
    parser.add_argument('--verify-imports', action='store_true', help='also import in fresh interpreters')
    args = parser.parse_args()
    if args.verify_imports and args.dist is None:
        parser.error('--verify-imports requires --dist')
    try:
        document = (ROOT / 'docs/STDLIB_STATUS.md').read_text()
        modules = compiled_modules(ROOT, document)
        if args.dist is not None:
            check_outputs(modules, args.dist)
        if args.verify_imports:
            verify_imports(modules, args.dist)
        if args.imports:
            print(f'Compiled Stdlib modules: {len(modules)}')
            print(' '.join(modules))
            if args.verify_imports:
                print('Imports passed: fresh interpreters, sorted and reverse order; no output')
        else:
            count = validate(ROOT, document)
            print(f'Stdlib status: {count} source modules covered exactly once; M5 selection valid')
    except (OSError, ValueError) as error:
        print(f'Stdlib status: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
