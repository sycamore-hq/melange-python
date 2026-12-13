# SPDX-License-Identifier: MIT
"""The published FFI programs and outputs are the compiled Dune fixtures."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def test_ffi_examples_match_documentation():
    document = (ROOT / 'docs/ffi.md').read_text()
    assert document.startswith('<!-- SPDX-License-Identifier: MIT -->')
    for name in ('sqrt', 'raw', 'value_error'):
        for filename, language in (('main.ml', 'ocaml'), ('expected.stdout', 'text')):
            source = (ROOT / 'tests/ffi' / name / filename).read_text()
            marker = f'<!-- example: {name}/{filename} -->\n```{language}\n'
            assert document.count(marker) == 1
            actual = document.split(marker)[1].split('```', 1)[0]
            assert actual == source
        for source in (ROOT / 'tests/ffi' / name).glob('*.ml*'):
            assert not re.search(r'\bmel\.', source.read_text())
    for target in re.findall(r'\]\(([^)]+)\)', document):
        if '://' not in target:
            assert (ROOT / 'docs' / target.split('#')[0]).is_file(), target
