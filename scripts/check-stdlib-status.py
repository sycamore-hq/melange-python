#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate the pinned upstream module inventory and planned M5 import set."""
from collections import Counter
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('compiler/jscomp/stdlib')
STATUSES = {'supported', 'partial', 'stub', 'unsupported', 'compiled'}
ISSUES = {801, *range(803, 818)}
EXCLUSIONS = {'Unix', 'Str', 'Dynlink', 'Thread', 'Condition', 'Semaphore', 'Effect'}
REQUIRED = set('Stdlib Lazy CamlinternalLazy Atomic CamlinternalAtomic Fun Bool Char Uchar Int Float Option Result Either Unit Pair Seq List Array String Bytes Buffer Hashtbl Map Set Queue Stack Random CamlinternalFormatBasics CamlinternalFormat Printf Format'.split())


def discover(root):
    modules = {}
    for path in sorted((root / SOURCE).iterdir()):
        if path.is_file() and path.suffix in {'.ml', '.mli'}:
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


def validate(root, document):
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
        if exit_check not in {'yes', 'no'} or (exit_check == 'yes') != (status != 'unsupported'):
            raise ValueError(f'{name}: invalid M5 exit selection')
        if name in REQUIRED and exit_check != 'yes':
            raise ValueError(f'{name}: required M5 exit module omitted')
        expected = {f'../{SOURCE}/{file}' for file in modules[name]}
        targets = re.findall(r'\]\(([^)]+)\)', sources)
        if set(targets) != expected or len(targets) != len(expected):
            raise ValueError(f'{name}: source files differ from disk')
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


def main():
    try:
        count = validate(ROOT, (ROOT / 'docs/STDLIB_STATUS.md').read_text())
    except (OSError, ValueError) as error:
        print(f'Stdlib status: {error}', file=sys.stderr)
        return 1
    print(f'Stdlib status: {count} source modules covered exactly once; M5 selection valid')
    return 0


if __name__ == '__main__':
    sys.exit(main())
