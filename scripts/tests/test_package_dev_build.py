# SPDX-License-Identifier: MIT
"""Exercise the generated git-pin recipe without rewriting release versions."""
import os
from pathlib import Path
import re
import runpy
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def parse_build_recipe(raw):
    """Parse opam's rendered command lists and the two standard arg filters."""
    lexer = shlex.shlex(raw, posix=True, punctuation_chars='[]{}')
    lexer.whitespace_split = True
    tokens = []
    for token in lexer:
        tokens.extend(token if re.fullmatch(r'[\[\]{}]+', token) else [token])
    commands = []
    assert tokens[0] == '['
    cursor = 1
    while tokens[cursor] != ']':
        assert tokens[cursor] == '['
        cursor += 1
        args = []
        while tokens[cursor] != ']':
            arg = tokens[cursor]
            cursor += 1
            condition = None
            if tokens[cursor] == '{':
                condition = tokens[cursor + 1]
                assert condition in ('with-test', 'with-doc')
                assert tokens[cursor + 2] == '}'
                cursor += 3
            args.append((arg, condition))
        cursor += 1
        commands.append(args)
    return commands


def test_git_pin_build_preserves_release_version(tmp_path):
    # Inherit the caller's opam environment, including its switch and safe
    # TMPDIR. CI uses the switch selected by setup-ocaml rather than a host name.
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    clone = tmp_path / 'clone'

    def run(*args, cwd=clone):
        return subprocess.run(args, cwd=cwd, env=env, check=True,
                              text=True, capture_output=True).stdout

    run('git', 'clone', '--quiet', '--no-local', str(ROOT), str(clone), cwd=tmp_path)
    assert run('git', 'rev-parse', 'HEAD') == run('git', 'rev-parse', 'HEAD', cwd=ROOT)
    # The caller may have an uncommitted release bump; this recipe builds HEAD.
    expected = runpy.run_path(str(clone / 'runtime/python/melange_runtime/__init__.py'))['__version__']
    originals = {name: (clone / name).read_bytes()
                 for name in ('dune-project', 'melange-python.opam')}

    def check_version():
        assert re.findall(r'^\(version ([^)]+)\)$',
                          (clone / 'dune-project').read_text(), re.M) == [expected]
        assert re.findall(r'^version: "([^"]+)"$',
                          (clone / 'melange-python.opam').read_text(), re.M) == [expected]
        assert run(sys.executable, 'scripts/package_version.py', '--check').strip() == expected

    check_version()
    opam_text = (clone / 'melange-python.opam').read_text()
    assert not re.search(r'\bsubst\b|\{\s*dev\s*\}', opam_text)
    for flags in ((), ('--strict',)):
        assert 'Passed.' in run('opam', 'lint', *flags, 'melange-python.opam')
    # opam show unwraps singleton lists, so parse the generated field itself.
    field = re.search(r'^build:\s*', opam_text, re.M)
    assert field is not None
    raw = opam_text[field.end():]
    recipe = parse_build_recipe(raw)
    assert recipe == [[(arg, None) for arg in
                       ('dune', 'build', '-p', 'name', '-j', 'jobs', '@install')]
                      + [('@runtest', 'with-test'), ('@doc', 'with-doc')]]
    # Git pins use dev=true, with-test=false and with-doc=false by default.
    # Execute the parsed commands, substituting opam variables and filters.
    values = {'name': 'melange-python', 'jobs': '2'}
    for command in recipe:
        run(*(values.get(arg, arg) for arg, condition in command if condition is None))
    check_version()
    run('dune', 'build', 'melange-python.opam')
    assert {name: (clone / name).read_bytes() for name in originals} == originals
    run(sys.executable, '-m', 'pytest', '-q',
        'scripts/tests/test_runtime_distribution.py::test_shared_release_version')
    check_version()
