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
            assert 'module List = List' in text
            assert 'module Obj =' not in text
            assert 'module Marshal =' not in text
            assert 'val string_of_int : int -> string' in text
            assert '"String"' not in text
    subprocess.run([sys.executable, str(ROOT / 'scripts/gen_py_rules.py'),
                    'stdlib-py', '--stdlib', '--check'], cwd=ROOT, check=True)


def test_source_locations_and_lazy_aliases(tmp_path):
    for stem in stdlib.selected():
        for ext in ('ml', 'mli'):
            target = tmp_path / f'{stem}.{ext}'
            stdlib.prepare(stem, ext, target)
            text = target.read_text()
            assert '"<stdin>"' not in text
            original = stdlib.source(stem, ext)
            if original:
                assert str(stdlib.UPSTREAM / original) in text
    text = (tmp_path / 'stdlib.mli').read_text()
    for stem in stdlib.selected():
        unit = stem[0].upper() + stem[1:]
        # Upstream exposes public aliases; bootstrap internals/Std_exit are private.
        if f'module {unit} ' in (stdlib.UPSTREAM / 'stdlib.cppo.mli').read_text():
            assert f'module {unit} = {unit}' in text


def test_atomic_builds_dependency_and_runtime_from_clean_sandbox():
    # A separate Dune build directory proves this single target owns its closure.
    import os
    import tempfile
    with tempfile.TemporaryDirectory(prefix='stdlib-build-', dir=ROOT / '_build') as directory:
        build_dir = Path(directory)
        subprocess.run(['dune', 'build', '--build-dir', str(build_dir), '--sandbox=symlink',
                        'stdlib-py/dist/Atomic.py'], cwd=ROOT, check=True,
                       capture_output=True, text=True)
        dist = build_dir / 'default/stdlib-py/dist'
        assert (dist / 'CamlinternalAtomic.py').exists()
        assert (dist / '.melange-python-cmj/camlinternalAtomic.cmj').exists()
        assert (dist / 'melange_runtime').is_dir()
        environment = os.environ.copy()
        environment.pop('PYTHONPATH', None)
        subprocess.run([sys.executable, '-c',
                        'import Atomic; assert Atomic.get(Atomic.make(42)) == 42'],
                       cwd=dist, env=environment, check=True)
