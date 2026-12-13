# SPDX-License-Identifier: MIT
"""Coverage and malformed-manifest regressions for the Stdlib inventory."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('stdlib_status', ROOT / 'scripts/check-stdlib-status.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
DOCUMENT = (ROOT / 'docs/STDLIB_STATUS.md').read_text()


def row(name):
    return next(line for line in DOCUMENT.splitlines() if line.startswith(f'| {name} |'))


def test_repository_inventory():
    assert checker.validate(ROOT, DOCUMENT) == len(checker.discover(ROOT))


@pytest.mark.parametrize('mutation,match', [
    (lambda text: text.replace(row('List') + '\n', ''), 'coverage'),
    (lambda text: text.replace(row('List'), row('List') + '\n' + row('List')), 'duplicates'),
    (lambda text: text.replace(row('List'), row('List') + '\n ' + row('List')), 'noncanonical table row'),
    (lambda text: text.replace(row('List'), row('List') + '\n' + row('List').strip('|')), 'noncanonical table row'),
    (lambda text: text.replace('| List |', '| StaleModule |'), 'unknown'),
    (lambda text: text.replace(row('Marshal'), row('Marshal').rsplit('|', 2)[0] + '| |'), 'missing reason'),
    (lambda text: text.replace(row('Sys'), row('Sys').rsplit('|', 2)[0] + '| |'), 'missing reason'),
    (lambda text: text.replace('| supported |', '| maybe |', 1), 'invalid status'),
    (lambda text: text.replace('| [NAT-812] |', '| [NAT-899] |', 1), 'invalid controlling issue'),
    (lambda text: text.replace(row('List'), row('List').replace('| yes |', '| no |')), 'exit selection'),
    (lambda text: text.replace(row('List'), row('List').replace('| supported |', '| unsupported |').replace('| yes |', '| no |')), 'required M5'),
    (lambda text: text.replace(row('Effect') + '\n', ''), 'exclusion'),
    (lambda text: text.replace(row('Unix'), '| Unix | unsupported | [NAT-801] | |'), 'missing unsupported reason'),
    (lambda text: text.replace('../compiler/jscomp/stdlib/list.ml)', '../compiler/jscomp/stdlib/stale.ml)'), 'source files'),
    (lambda text: text + '\n[broken](missing-relative-file.md)\n', 'broken relative link'),
    (lambda text: text.replace('[NAT-811]: https://linear.app/scull7/issue/NAT-811', ''), 'missing Linear link'),
])
def test_rejects_invalid_manifest(mutation, match):
    with pytest.raises(ValueError, match=match):
        checker.validate(ROOT, mutation(DOCUMENT))


def test_discovers_new_modules_and_pairs_cppos(tmp_path):
    source = tmp_path / checker.SOURCE
    source.mkdir(parents=True)
    for filename in ('newUnit.cppo.ml', 'newUnit.mli', 'interface_only.mli', 'dune'):
        (source / filename).touch()
    assert checker.discover(tmp_path) == {
        'NewUnit': {'newUnit.cppo.ml', 'newUnit.mli'},
        'Interface_only': {'interface_only.mli'},
    }
    with pytest.raises(ValueError, match='coverage'):
        checker.validate(tmp_path, DOCUMENT)


def test_empty_tree_is_rejected(tmp_path):
    (tmp_path / checker.SOURCE).mkdir(parents=True)
    with pytest.raises(ValueError, match='empty source'):
        checker.validate(tmp_path, DOCUMENT)
