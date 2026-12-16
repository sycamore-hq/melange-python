#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate a full Melange suite run and publish deterministic test counts."""
import argparse
from collections import Counter, defaultdict
import html
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tomllib
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ('pass', 'compile_error', 'execution_error', 'timeout')


def entries_by_path(entries, statuses, label):
    if not isinstance(entries, list):
        raise ValueError(f'{label} must be a list')
    indexed = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f'invalid {label} entry')
        path = entry.get('path')
        if (not isinstance(path, str) or not path or '\\' in path
                or PurePosixPath(path).is_absolute() or '..' in PurePosixPath(path).parts):
            raise ValueError(f'invalid repository path in {label}: {path!r}')
        if path in indexed:
            raise ValueError(f'duplicate {label} path: {path}')
        if entry.get('status') not in statuses:
            raise ValueError(f'invalid {label} status for {path}: {entry.get("status")!r}')
        indexed[path] = entry
    return indexed


def diagnostic(text):
    """Remove checkout/staging paths while preserving stable diagnostic content."""
    # Only multi-segment filesystem paths at diagnostic token boundaries.
    # Single-slash tokens, closing tags and URL slashes are diagnostic content.
    def normalize_path(path):
        prefix = str(ROOT) + '/'
        return path[len(prefix):] if path.startswith(prefix) else '<absolute-path>'

    def filesystem_path(path, *, known_root=False):
        components = path[1:].split('/')
        if (not path.startswith('/') or len(components) < 2
                or re.search(r'[:;,<>\r\n]', path)
                or any(not part or part != part.strip() for part in components)):
            return False
        if known_root and path.startswith(str(ROOT) + '/'):
            return True
        words = [bool(re.search(r'\w', part)) for part in components]
        return any(words) and all(part in ('.', '..') or word
                                  for part, word in zip(components, words))

    def normalize_unquoted(match):
        path = match.group()
        return normalize_path(path) if filesystem_path(path) else path

    # Consume entire path components, including POSIX filename punctuation.
    # Slashes separate components; diagnostic quoting/bracketing ends a token.
    segment = r"""[^\s/"'`()\[\]{}<>,;:]+"""
    unquoted = rf"""(?<![^\s"'(:])/(?:{segment}/)+{segment}"""
    # Match quoted paths/URLs as one token. Escaped quotes and the
    # other quote character belong to its contents, never to the next token.
    quoted = r'''(?P<quote>["'])(?P<content>(?:/|[A-Za-z][A-Za-z0-9+.-]*://)(?:\\.|(?!(?P=quote))[^\\\r\n])*)(?P=quote)'''

    def normalize(match):
        if match.group('quote') is None:
            return normalize_unquoted(match)
        quote, content = match.group('quote', 'content')
        if not content.startswith('/'):
            return match.group()  # A quoted URL is never a filesystem path.
        # Decode quote/backslash escapes before checking components and the
        # exact checkout prefix. Internal spaces are legitimate filename data;
        # whitespace at component boundaries and prose separators are not.
        path = re.sub(r'\\([\\' + quote + r'])', r'\1', content)
        if filesystem_path(path, known_root=True):
            content = normalize_path(path)
            content = content.replace('\\', '\\\\').replace(quote, '\\' + quote)
        else:
            # Preserve operator prose and normalize only genuine embedded paths.
            content = re.sub(unquoted, normalize_unquoted, content)
        return quote + content + quote

    # Explicit compiler/traceback locations identify a filename unambiguously,
    # including punctuation that would be diagnostic prose elsewhere. Process
    # them first and protect their contents from the general heuristic below.
    location = r'''\bFile\s+(?P<loc_quote>["'])(?P<loc_content>(?:\\.|(?!(?P=loc_quote))[^\\\r\n])+)(?P=loc_quote)(?=\s*,\s*lines?\s+\d+\b)'''
    pieces, cursor = [], 0
    for match in re.finditer(location, text):
        pieces.append(re.sub(quoted + '|' + unquoted, normalize, text[cursor:match.start()]))
        header = match.group()
        quote, content = match.group('loc_quote', 'loc_content')
        path = re.sub(r'\\([\\' + quote + r'])', r'\1', content)
        if path.startswith('/'):
            content = normalize_path(path).replace('\\', '\\\\').replace(quote, '\\' + quote)
            start = match.start('loc_content') - match.start()
            end = match.end('loc_content') - match.start()
            header = header[:start] + content + header[end:]
        pieces.append(header)
        cursor = match.end()
    pieces.append(re.sub(quoted + '|' + unquoted, normalize, text[cursor:]))
    return ''.join(pieces)


def inline_code(text):
    """Render diagnostics literally, including arbitrary backtick runs."""
    text = re.sub(r'\r\n?|\n', ' ', text)
    fence = '`' * (max((len(run) for run in re.findall(r'`+', text)), default=0) + 1)
    if (text.startswith('`') or text.endswith('`')
            or (text.startswith(' ') and text.endswith(' ') and text.strip(' '))):
        text = ' ' + text + ' '
    return fence + text + fence


def cell(text):
    return html.escape(' '.join(text.split())).replace('|', '&#124;').replace('`', '&#96;')


def link(path):
    label = cell(path).replace('[', '&#91;').replace(']', '&#93;').replace('\\', '&#92;')
    return f'[{label}](../{quote(path, safe="/")})'


def blackbox_inventory():
    entries = json.loads((ROOT / 'tests/blackbox-py/manifest.json').read_text())['tests']
    paths = [e['path'] for e in entries]
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests/blackbox-py').glob('*.t')}
    if len(paths) != len(set(paths)) or set(paths) != actual:
        raise ValueError('blackbox manifest coverage mismatch or duplicate')
    for entry in entries:
        upstream = entry['upstream']
        if upstream is not None and (not upstream.startswith('compiler/test/blackbox-tests/')
                                     or '..' in Path(upstream).parts
                                     or not (ROOT / upstream).is_file()):
            raise ValueError('invalid blackbox upstream source')
    return sorted(entries, key=lambda e: e['path'])


def blackbox_section(results):
    if not isinstance(results, dict) or type(results.get('schema_version')) is not int or results['schema_version'] != 1:
        raise ValueError('invalid blackbox schema_version')
    rows = entries_by_path(results.get('results'), ('pass', 'fail'), 'blackbox results')
    expected = {e['path']: e['upstream'] for e in blackbox_inventory()}
    if rows.keys() != expected.keys():
        raise ValueError('blackbox coverage mismatch: missing or extra results')
    for path, row in rows.items():
        duration = row.get('duration_ms')
        code = row.get('exit_code')
        if (row.get('upstream') != expected[path] or 'upstream' not in row
                or type(duration) not in (int, float) or duration < 0
                or (type(duration) is float and not math.isfinite(duration))
                or type(code) is not int or (code == 0) != (row['status'] == 'pass')):
            raise ValueError(f'invalid blackbox result: {path}')
    passed = sum(r['status'] == 'pass' for r in rows.values())
    lines = ['## Ported Python blackbox tests', '',
             'Excluded from the Melange applicable 70% pass-rate calculation and test total.', '',
             f'Total: {len(rows)}; pass: {passed}; fail: {len(rows) - passed}.', '',
             '| Test | Upstream source | Status |', '| --- | --- | --- |']
    for path, row in sorted(rows.items()):
        source = link(row['upstream']) if row['upstream'] else 'MIT Python regression (no pinned upstream source)'
        lines.append(f"| {link(path)} | {source} | {row['status']} |")
    return '\n'.join(lines) + '\n'


def render(results, classification, blackbox=None):
    files = entries_by_path(classification['files'], ('applicable', 'skip', 'support'), 'classification')
    rows = entries_by_path(results['results'], STATUSES, 'results')
    applicable = {p for p, e in files.items() if e['status'] == 'applicable'}
    missing, extra = applicable - rows.keys(), rows.keys() - applicable
    if missing or extra:
        raise ValueError(f'coverage mismatch: missing={sorted(missing)} extra={sorted(extra)}')
    counts = Counter(e['status'] for e in rows.values())
    inventory = Counter(e['status'] for e in files.values())
    skips = defaultdict(list)
    failures = defaultdict(list)
    for path, entry in files.items():
        if entry['status'] == 'skip':
            category = entry.get('reason_category')
            if not isinstance(category, str) or not category:
                raise ValueError(f'missing skip reason_category: {path}')
            skips[category].append(path)
    for path, entry in rows.items():
        status, phase = entry['status'], entry.get('phase')
        if phase not in (('done',) if status == 'pass' else ('compile', 'execute')):
            raise ValueError(f'invalid phase for {path}: {phase!r}')
        if status == 'compile_error' and phase != 'compile' or status == 'execution_error' and phase != 'execute':
            raise ValueError(f'status/phase mismatch: {path}')
        if status != 'pass':
            error = entry.get('first_error')
            if not isinstance(error, str) or not error.strip():
                raise ValueError(f'missing first_error: {path}')
            failures[diagnostic(error)].append((path, status, phase))
    n, passed = len(applicable), counts['pass']
    rate = f'{100 * passed / n:.2f}%' if n else '0.00%'
    failed = sum(counts[s] for s in STATUSES[1:])
    summary = f'applicable={n} pass={passed} ({rate}) fail={failed} skip={inventory["skip"]}'
    table = ['| Metric | Count |', '| --- | ---: |',
             f'| Applicable | {n} |', f'| Pass | {passed} |', f'| Pass rate | {rate} |',
             f'| Fail | {failed} |', f'| Compile error | {counts["compile_error"]} |',
             f'| Execution error | {counts["execution_error"]} |', f'| **Timeout** | {counts["timeout"]} |',
             f'| Skip | {inventory["skip"]} |',
             f'| Test total (applicable + skip) | {n + inventory["skip"]} |',
             f'| Support (excluded from test totals) | {inventory["support"]} |']
    compact = summary + '\n\n' + '\n'.join(table) + '\n'
    lines = ['<!-- SPDX-License-Identifier: MIT -->', '# Melange suite test dashboard', '', compact,
             'Pass rate is pass / applicable × 100. Skips and support files are excluded from that denominator.',
             '', '## Failures grouped by first_error', '']
    if not failures:
        lines += ['None.', '']
    for error, entries in sorted(failures.items(), key=lambda pair: (-len(pair[1]), pair[0])):
        lines += [f'### {inline_code(error)} ({len(entries)})', '']
        for path, status, phase in sorted(entries):
            label = '**TIMEOUT**' if status == 'timeout' else status
            lines.append(f'- {link(path)} — {label} / {phase}')
        lines.append('')
    lines += ['## Skips grouped by reason category', '']
    if not skips:
        lines += ['None.', '']
    for category, paths in sorted(skips.items(), key=lambda pair: (-len(pair[1]), pair[0])):
        lines += [f'### {cell(category)} ({len(paths)})', '']
        lines += [f'- {link(path)}' for path in sorted(paths)]
        lines.append('')
    if blackbox is not None:
        section = blackbox_section(blackbox)
        compact += '\n' + section
        lines += [section, '']
    lines += ['## Reproduce', '', 'Run from the repository root with the project opam environment active:', '',
              '```sh', 'python3 scripts/run_blackbox_py.py', 'python3 scripts/run_melange_suite.py', 'python3 scripts/suite_report.py --blackbox-results _build/melange-suite/blackbox-results.json', '```', '']
    return summary, compact, '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=ROOT / '_build/melange-suite/results.json')
    parser.add_argument('--blackbox-results', type=Path)
    parser.add_argument('--classification', type=Path, default=ROOT / 'tests/melange-suite/classification.toml')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/test-dashboard.md')
    parser.add_argument('--summary-file', type=Path)
    parser.add_argument('--github-step-summary', action='store_true')
    args = parser.parse_args(argv)
    try:
        summary, compact, report = render(json.loads(args.results.read_text()),
                                          tomllib.loads(args.classification.read_text()),
                                          json.loads(args.blackbox_results.read_text()) if args.blackbox_results else None)
        destinations = {args.summary_file} if args.summary_file else set()
        github = os.environ.get('GITHUB_STEP_SUMMARY')
        if args.github_step_summary and not github:
            raise ValueError('--github-step-summary requires GITHUB_STEP_SUMMARY')
        if github:
            destinations.add(Path(github))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report)
        for path in sorted(destinations):
            with path.open('a') as stream:
                stream.write(compact + '\n')
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f'suite report: {error}\n')
    print(summary)
    return 0


if __name__ == '__main__':
    sys.exit(main())
