#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synchronize release metadata from the sdist-local runtime version."""
import argparse
from pathlib import Path
import re
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def check(write=False):
    package = ROOT / 'runtime/python'
    metadata = tomllib.loads((package / 'pyproject.toml').read_text())
    assert metadata['project']['dynamic'] == ['version']
    assert metadata['tool']['hatch']['version']['path'] == 'melange_runtime/__init__.py'
    source = (package / 'melange_runtime/__init__.py').read_text()
    version = re.search(r'^__version__ = "([0-9]+\.[0-9]+\.[0-9]+)"$', source, re.M).group(1)
    project = ROOT / 'dune-project'
    if write:
        text = project.read_text()
        text = re.sub(r'^\(version [^\n]+\)\n', '', text, flags=re.M)
        project.write_text(text.replace('(name melange-python)\n',
                                       f'(name melange-python)\n(version {version})\n', 1))
        subprocess.run(['dune', 'build', 'melange-python.opam'], cwd=ROOT, check=True)
    for name, pattern in (('dune-project', r'^\(version ([^)]+)\)$'),
                          ('melange-python.opam', r'^version: "([^"]+)"$')):
        actual = re.findall(pattern, (ROOT / name).read_text(), re.M)
        if actual != [version]:
            raise SystemExit(f'{name} version mismatch: expected {version}, found {actual}; '
                             'run scripts/package_version.py --write')
    return version


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group(required=True)
    flags.add_argument('--write', action='store_true')
    flags.add_argument('--check', action='store_true')
    args = parser.parse_args()
    print(check(write=args.write))
