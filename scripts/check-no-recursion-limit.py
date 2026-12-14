#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reject recursion-limit mutators in every tracked project source.

Scan source text, including raw-code strings and aliases, rather than only
obvious calls: importing or obtaining a mutator is also forbidden. Documentation
is not executable source. Only this checker is exempt; regression fixtures are
created in temporary Git repositories and never checked in.
"""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SUFFIXES = {'.py', '.ml', '.mli', '.sh', '.bash', '.c', '.h', '.cc',
                   '.cpp', '.hpp', '.js', '.ts', '.mjs', '.t', '.re', '.rei',
                   '.mll', '.mly', '.mlp', '.awk', '.nix', '.opam', '.template',
                   '.yml', '.yaml', '.toml', '.sexp', '.inc', '.mk', '.mak', '.make'}
FORBIDDEN = re.compile(r'\b(?:setrecursionlimit|Py_SetRecursionLimit)\b')


def main():
    files = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).split(b'\0')
    failed = False
    for raw in files:
        if not raw:
            continue
        path = ROOT / raw.decode('utf-8', 'surrogateescape')
        if path.resolve() == Path(__file__).resolve():
            continue
        name = path.name.lower()
        build_file = (name in {'makefile', 'gnumakefile', 'bsdmakefile'}
                      or name.startswith(('makefile.', 'gnumakefile.',
                                          'bsdmakefile.', 'dune')))
        if path.suffix.lower() not in SOURCE_SUFFIXES and not build_file:
            # Also cover extensionless executable scripts.
            if not path.is_file() or not path.read_bytes().startswith(b'#!'):
                continue
        for number, line in enumerate(path.read_text(errors='surrogateescape').splitlines(), 1):
            if FORBIDDEN.search(line):
                print(f'{path.relative_to(ROOT)}:{number}: recursion limit mutator forbidden',
                      file=sys.stderr)
                failed = True
    if not failed:
        print('check-no-recursion-limit: ok')
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
