#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare golden output with OCaml 5.3.0; see crosscheck-native.sh."""
import argparse
import difflib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def validate_metadata(case):
    allowed = {'expected.stdout', 'expected.stderr', 'expected.exit',
               'expected.phase', 'expected.stdout.contains', 'expected.stderr.contains'}
    for entry in sorted(case.glob('expected.*')):
        if entry.name not in allowed:
            raise ValueError(f'{case.name}: unknown expectation file {entry.name}')
        if not entry.is_file():
            raise ValueError(f'{case.name}: {entry.name} must be a file')
    phase_file = case / 'expected.phase'
    phase = phase_file.read_text().strip() if phase_file.exists() else 'run'
    if phase not in ('compile', 'run'):
        raise ValueError(f'{case.name}: expected.phase must be compile or run')
    exit_file = case / 'expected.exit'
    if exit_file.exists():
        try:
            int(exit_file.read_text().strip())
        except ValueError as error:
            raise ValueError(f'{case.name}: expected.exit: {error}') from error
    return phase


def discover(root):
    cases = sorted((p for p in root.iterdir()
                    if p.is_dir() and not p.name.startswith(('.', '_'))),
                   key=lambda p: p.name)
    for case in cases:
        if not re.fullmatch(r'[a-z][a-z0-9_-]*', case.name):
            raise ValueError(f'{case.name}: invalid case name')
        if not (case / 'main.ml').is_file():
            raise ValueError(f'{case.name}: missing main.ml')
        if validate_metadata(case) == 'compile':
            raise ValueError(f'{case.name}: expected.phase=compile is unsupported by the native runtime crosscheck')
    return cases


def exclusions(path, cases):
    names = {case.name for case in cases}
    result = {}
    for number, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.count('|') != 1:
            raise ValueError(f'{path}:{number}: expected exactly one |')
        name, reason = (part.strip() for part in line.split('|'))
        if not name or not reason:
            raise ValueError(f'{path}:{number}: empty case name or reason')
        if name in result:
            raise ValueError(f'{path}:{number}: duplicate case {name}')
        if name not in names:
            raise ValueError(f'{path}:{number}: nonexistent case {name}')
        result[name] = reason
    return result


def compare(case, result):
    problems = []
    exit_file = case / 'expected.exit'
    expected_exit = int(exit_file.read_text().strip()) if exit_file.exists() else 0
    if result.returncode != expected_exit:
        problems.append(f'exit status: expected {expected_exit}, actual {result.returncode}')
    for stream in ('stdout', 'stderr'):
        reference = case / f'expected.{stream}'
        contains = case / f'expected.{stream}.contains'
        actual = getattr(result, stream)
        if contains.exists() and contains.read_bytes() not in actual:
            problems.append(f'{stream}: missing required substring {contains.read_bytes()!r}')
        if reference.exists() or not contains.exists():
            expected = reference.read_bytes() if reference.exists() else b''
            if expected != actual:
                diff = ''.join(difflib.unified_diff(
                    [repr(line) + '\n' for line in expected.splitlines(keepends=True)],
                    [repr(line) + '\n' for line in actual.splitlines(keepends=True)],
                    fromfile=f'{case.name}/expected.{stream}',
                    tofile=f'{case.name}/native.{stream}'))
                problems.append(f'{stream} differs\n{diff}')
    return problems


def run_case(case, work, compiler, env):
    work.mkdir()
    shutil.copyfile(case / 'main.ml', work / 'main.ml')
    compiled = subprocess.run([compiler, '-o', 'main.exe', 'main.ml'], cwd=work,
                              env=env, capture_output=True)
    if compiled.returncode:
        return [f'compilation failed ({compiled.returncode})\n'
                + (compiled.stdout + compiled.stderr).decode('utf-8', 'backslashreplace')], False
    result = subprocess.run([str(work / 'main.exe')], cwd=work, env=env,
                            stdin=subprocess.DEVNULL, capture_output=True)
    return compare(case, result), True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, default=ROOT / 'tests/golden')
    parser.add_argument('--exclusions', type=Path, default=ROOT / 'scripts/native-crosscheck-exclusions.txt')
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--compiler', help='default: ocamlopt, falling back to ocamlc')
    parser.add_argument('--audit-excluded', action='store_true',
                        help='also compile/run excluded cases; fail if any now match')
    args = parser.parse_args()
    try:
        cases = discover(args.cases.resolve())
        excluded = exclusions(args.exclusions, cases)
        if len(cases) < 20:
            raise ValueError(f'only {len(cases)} golden cases discovered; require >= 20')
        compiler = args.compiler or shutil.which('ocamlopt') or shutil.which('ocamlc')
        if not compiler:
            raise ValueError('OCaml 5.3.0 compiler not found')
        # No inherited OCAMLRUNPARAM (backtraces/stack limits), OCAMLPARAM,
        # library overrides, or locale. Each program also gets its own cwd.
        env = {key: os.environ[key] for key in ('PATH', 'TMPDIR') if key in os.environ}
        env.update(LC_ALL='C', TZ='UTC', OCAMLRUNPARAM='b=0')
        version = subprocess.check_output([compiler, '-version'], env=env, text=True).strip()
        if version != '5.3.0':
            raise ValueError(f'require OCaml 5.3.0, found {version}')
        print(f'native: {compiler} {version}')
        passed = failed = audited = 0
        for case in cases:
            if case.name in excluded:
                print(f'EXCLUDE {case.name}: {excluded[case.name]}')
                if not args.audit_excluded:
                    continue
            problems, compiled = run_case(case, args.work.resolve() / case.name, compiler, env)
            if case.name in excluded:
                if problems and compiled:
                    audited += 1
                    print(f'AUDIT {case.name}: confirmed divergence\n' + '\n'.join(problems))
                    continue
                # A compile failure is not evidence for a runtime-width exclusion.
                problems = problems or ['excluded case matches native; remove exclusion']
            elif not problems:
                passed += 1
                print(f'PASS {case.name}')
                continue
            failed += 1
            print(f'FAIL {case.name}: ' + '\n'.join(problems), file=sys.stderr)
        print(f'native summary: total={len(cases)}, passed={passed}, excluded={len(excluded)}, failed={failed}, audited={audited}')
        return 1 if failed else 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'native: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
