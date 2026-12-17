#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synchronize release metadata from the sdist-local runtime version."""
import argparse
from pathlib import Path
import re
import runpy
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
# Load the same standalone helper executed by Hatch, including in an sdist.
_BUILD_VERSION = runpy.run_path(str(ROOT / 'runtime/python/build_version.py'))
release_version = _BUILD_VERSION['release_version']
VERSION_PATTERN = _BUILD_VERSION['VERSION_PATTERN']
read_version = _BUILD_VERSION['read_version']


def check(write=False):
    package = ROOT / 'runtime/python'
    metadata = tomllib.loads((package / 'pyproject.toml').read_text())
    assert metadata['project']['dynamic'] == ['version']
    if metadata['tool']['hatch']['version'] != {
            'source': 'code', 'path': 'build_version.py', 'expression': 'read_version()'}:
        raise SystemExit('Hatch must call build_version.read_version()')
    if metadata['tool']['hatch']['build'].get('hooks') != {'custom': {'path': 'hatch_build.py'}}:
        raise SystemExit('Hatch must validate every build with hatch_build.py')
    version = read_version()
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
