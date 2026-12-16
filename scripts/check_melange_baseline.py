#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail on lost Melange passes; --update adds passes without removing history.

Reclassified baseline entries are errors in both modes. Review and explicitly
remove such entries before updating. Updates still exit 1 for regressions and
retain every existing entry, including failures and missing results.
"""
import argparse
import json
from pathlib import Path, PurePosixPath
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
HEADER = '# SPDX-License-Identifier: MIT'
STATUSES = ('pass', 'compile_error', 'execution_error', 'timeout')


def valid_path(path):
    return (isinstance(path, str) and bool(path) and path == path.strip()
            and not any(c.isspace() for c in path) and '\\' not in path
            and not PurePosixPath(path).is_absolute()
            and '..' not in PurePosixPath(path).parts
            and str(PurePosixPath(path)) == path and path.endswith('.ml'))


def index_entries(entries, statuses, label):
    if not isinstance(entries, list):
        raise ValueError(f'{label} must be a list')
    indexed = {}
    for entry in entries:
        if not isinstance(entry, dict) or not valid_path(entry.get('path')):
            raise ValueError(f'invalid {label} entry: {entry!r}')
        path = entry['path']
        if path in indexed:
            raise ValueError(f'duplicate {label} path: {path}')
        if entry.get('status') not in statuses:
            raise ValueError(f'invalid {label} status: {path}: {entry.get("status")!r}')
        if label == 'results' and not isinstance(entry.get('first_error', ''), str):
            raise ValueError(f'invalid first_error: {path}')
        indexed[path] = entry
    return indexed


def compare(baseline, results, classification):
    files = index_entries(classification['files'], ('applicable', 'skip', 'support'), 'classification')
    rows = index_entries(results['results'], STATUSES, 'results')
    applicable = {p for p, e in files.items() if e['status'] == 'applicable'}
    for path in baseline:
        if not valid_path(path):
            raise ValueError(f'invalid baseline path: {path!r}')
    if len(baseline) != len(set(baseline)):
        raise ValueError('duplicate baseline paths')
    if baseline != sorted(baseline):
        raise ValueError('baseline paths must be sorted')
    stale = set(baseline) - applicable
    if stale:
        raise ValueError(f'non-applicable baseline paths (review reclassification explicitly): {sorted(stale)}')
    extra = rows.keys() - applicable
    if extra:
        raise ValueError(f'non-applicable results paths: {sorted(extra)}')
    regressions = [(p, rows.get(p, {}).get('status', 'missing'),
                    rows.get(p, {}).get('first_error', '') or 'no diagnostic recorded')
                   for p in baseline if rows.get(p, {}).get('status') != 'pass']
    new = sorted(p for p, e in rows.items() if e['status'] == 'pass' and p not in baseline)
    return regressions, new


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=ROOT / 'tests/melange-suite/baseline.txt')
    parser.add_argument('--results', type=Path, default=ROOT / '_build/melange-suite/results.json')
    parser.add_argument('--classification', type=Path, default=ROOT / 'tests/melange-suite/classification.toml')
    parser.add_argument('--update', action='store_true', help='merge new passes; retain failures and missing entries')
    args = parser.parse_args(argv)
    try:
        raw = args.baseline.read_bytes()
        if b'\r' in raw or (raw and not raw.endswith(b'\n')):
            raise ValueError('baseline must use LF endings and end with a newline')
        lines = raw.decode('utf-8').split('\n')
        if lines[0] != HEADER:
            raise ValueError(f'baseline line 1 must be exactly {HEADER!r}')
        baseline = lines[1:-1]
        regressions, new = compare(baseline, json.loads(args.results.read_text()),
                                   tomllib.loads(args.classification.read_text()))
        if args.update:
            merged = sorted(set(baseline) | set(new))
            args.baseline.write_bytes((HEADER + '\n' + ''.join(p + '\n' for p in merged)).encode('utf-8'))
            print(f'Updated baseline: {len(merged)} files; retained all {len(baseline)} existing entries')
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f'Melange baseline: {error}\n')
    print(f'Melange baseline: {len(baseline)} files, {len(regressions)} regressions, {len(new)} newly passing')
    for path, status, error in regressions:
        print(f'REGRESSION {path}: {status}: {error}')
    for path in new:
        print(f'NEW PASS {path}')
    return 1 if regressions else 0


if __name__ == '__main__':
    sys.exit(main())
