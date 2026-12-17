#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synchronize release metadata from the sdist-local runtime version."""
import argparse
import ast
from pathlib import Path
import re
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = r'(?:0|[1-9][0-9]*)'
VERSION_PATTERN = rf"""^__version__[ \t]*=[ \t]*(['"])(?P<version>{COMPONENT}\.{COMPONENT}\.{COMPONENT})\1[ \t]*$"""


def release_version(source):
    """Accept only literal MAJOR.MINOR.PATCH releases, with no normalization."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise SystemExit(f'invalid release assignment: {exc.msg}') from None
    assignments = [node for node in tree.body
                   if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == '__version__'
                           for target in node.targets)]
    if len(assignments) != 1:
        raise SystemExit('expected exactly one literal __version__ assignment')
    try:
        version = ast.literal_eval(assignments[0].value)
    except (ValueError, TypeError):
        raise SystemExit('invalid release assignment: expected one plain string literal') from None
    if not isinstance(version, str) or not re.fullmatch(rf'{COMPONENT}\.{COMPONENT}\.{COMPONENT}', version):
        raise SystemExit(f'invalid release version {version!r}: expected canonical '
                         'MAJOR.MINOR.PATCH with no leading zeros')
    matches = list(re.finditer(VERSION_PATTERN, source, re.M))
    assignment = assignments[0]
    if (len(matches) != 1 or matches[0].group('version') != version
            or assignment.col_offset != 0 or assignment.lineno != assignment.end_lineno
            or source[:matches[0].start()].count('\n') + 1 != assignment.lineno
            or len(assignment.targets) != 1):
        raise SystemExit('invalid release assignment: expected one plain single-line '
                         '__version__ string literal')
    # Keep this version source inert: no branches, other assignments (including
    # VERSION), or executable statements can override Python's literal value.
    allowed = [assignment]
    if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(tree.body[0].value, ast.Constant) and isinstance(tree.body[0].value.value, str):
        allowed.insert(0, tree.body[0])
    if tree.body != allowed:
        raise SystemExit('invalid release assignment: only a module docstring and '
                         'the __version__ assignment are allowed')
    return version


def check(write=False):
    package = ROOT / 'runtime/python'
    metadata = tomllib.loads((package / 'pyproject.toml').read_text())
    assert metadata['project']['dynamic'] == ['version']
    assert metadata['tool']['hatch']['version']['path'] == 'melange_runtime/__init__.py'
    if metadata['tool']['hatch']['version'].get('pattern') != VERSION_PATTERN:
        raise SystemExit('Hatch version pattern must match package_version.VERSION_PATTERN')
    source = (package / 'melange_runtime/__init__.py').read_text()
    version = release_version(source)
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
