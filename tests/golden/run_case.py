#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile one golden case and compare the selected process's exact output."""
import argparse
import difflib
import os
from pathlib import Path
import shutil
import subprocess
import sys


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


def compare(case: Path, result: subprocess.CompletedProcess, phase: str) -> bool:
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
                    tofile=f'{case.name}/actual.{stream}'))
                problems.append(f'{stream} differs\n{diff}')
    for problem in problems:
        print(f'{case.name}: {phase} {problem}', file=sys.stderr)
    return not problems


def run_case(case: Path, melpy: Path, melangelib: str, output: Path, melppx: Path | None = None) -> bool:
    if not (case / 'main.ml').is_file() or not (case / 'expected.stdout').is_file():
        raise ValueError(f'{case.name}: main.ml and expected.stdout are required')
    phase = validate_metadata(case)
    # Dune paths may be relative to its action directory; compilation changes cwd.
    melangelib = os.pathsep.join(str(Path(path).resolve()) for path in melangelib.split(os.pathsep))
    env = dict(os.environ, MELANGELIB=melangelib)
    env.pop('PYTHONPATH', None)
    work = output
    work.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(case / 'main.ml', work / 'main.ml')
    py_library = Path(melangelib.split(os.pathsep)[0]) / 'Py.py'
    if py_library.is_file():
        shutil.copyfile(py_library, work / 'Py.py')
    for library in melangelib.split(os.pathsep):
        for module in Path(library).glob('*.py'):
            shutil.copyfile(module, work / module.name)
        metadata = work / '.melange-python-cmj'
        metadata.mkdir(exist_ok=True)
        for cmj in (Path(library) / '.melange-python-cmj').glob('*.cmj'):
            shutil.copyfile(cmj, metadata / cmj.name)
    command = [str(melpy), '--target', 'python', '-o', 'main.py']
    if (case / 'use-ppx').exists():
        if melppx is None:
            raise ValueError('use-ppx requires --melppx')
        command += ['-ppx', str(melppx)]
    compiled = subprocess.run(
        command + ['main.ml'],
        cwd=work, env=env, capture_output=True,
    )
    if phase == 'compile':
        return compare(case, compiled, 'compile')
    if compiled.returncode:
        print(f'{case.name}: compilation failed (exit {compiled.returncode})', file=sys.stderr)
        sys.stderr.write(compiled.stdout.decode('utf-8', errors='backslashreplace'))
        sys.stderr.write(compiled.stderr.decode('utf-8', errors='backslashreplace'))
        return False
    subprocess.run(['python3', '-m', 'py_compile', 'main.py'], cwd=work, env=env, check=True)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    result = subprocess.run(
        ['python3', 'main.py'], cwd=work, env=env, capture_output=True,
    )
    return compare(case, result, 'run')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', type=Path, required=True)
    parser.add_argument('--melpy', type=Path, required=True)
    parser.add_argument('--melangelib', required=True)
    parser.add_argument('--melppx', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        return 0 if run_case(args.case.resolve(), args.melpy.resolve(), args.melangelib, args.output.resolve(), args.melppx.resolve() if args.melppx else None) else 1
    except (ValueError, OSError) as error:
        print(f'{args.case.name}: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
