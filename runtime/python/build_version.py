# SPDX-License-Identifier: MIT
"""Shared release validation for Hatch builds and opam metadata synchronization."""
import ast
from pathlib import Path
import re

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



def read_version():
    source = Path(__file__).resolve().parent / 'melange_runtime/__init__.py'
    return release_version(source.read_text(encoding='utf-8'))
