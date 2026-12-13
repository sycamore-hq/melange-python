# SPDX-License-Identifier: MIT
"""The bootstrap must use every selected signature without JS/unsupported edges."""
import importlib.util
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('stdlib_py', ROOT / 'scripts/stdlib_py.py')
stdlib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stdlib)


def test_selected_interfaces_and_committed_rules(tmp_path):
    assert len(stdlib.selected()) == 45
    rules = stdlib.generate(ROOT / 'stdlib-py')
    assert rules == (ROOT / 'stdlib-py/dune.inc').read_text()
    assert 'compiler/jscomp/stdlib/.stdlib.objs' not in rules
    for stem in stdlib.selected():
        assert f'dist/{stem}.cmi' in rules
    for stem in ('stdlib', 'float', 'domain', 'lazy'):
        target = tmp_path / f'{stem}.mli'
        stdlib.prepare(stem, 'mli', target)
        text = target.read_text()
        assert '[@@mel.scope' not in text
        if stem == 'domain':
            assert 'val join :' not in text
        if stem == 'lazy':
            assert 'module Mutexed : sig' not in text
        if stem == 'stdlib':
            assert 'module Arg =' not in text
            assert 'external ( + )' in text
    subprocess.run([sys.executable, str(ROOT / 'scripts/gen_py_rules.py'),
                    'stdlib-py', '--stdlib', '--check'], cwd=ROOT, check=True)
