# SPDX-License-Identifier: MIT
"""Compiled formatting metadata, standalone imports and native output contracts."""
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope='module')
def dist():
    subprocess.run(['dune', 'build', '@stdlib-py/formatting'], cwd=ROOT, check=True)
    return ROOT / '_build/default/stdlib-py/dist'


def environment(dist):
    env = dict(os.environ, MELANGELIB=str(dist))
    env.pop('PYTHONPATH', None)
    return env


@pytest.mark.parametrize('unit', ['CamlinternalFormat', 'Printf', 'Format'])
def test_standalone_import(dist, unit):
    stem = unit[0].lower() + unit[1:]
    assert (dist / (stem + '.cmi')).is_file()
    assert (dist / '.melange-python-cmj' / (stem + '.cmj')).is_file()
    subprocess.run([sys.executable, '-c', f'import {unit}'], cwd=dist,
                   env=environment(dist), check=True)


def compile_source(dist, tmp_path, source):
    (tmp_path / 'main.ml').write_text(source)
    subprocess.run([str(ROOT / '_build/default/compiler/bin/melc_main.exe'),
                    '--target', 'python', '-I', str(dist), '-o', 'Main.py', 'main.ml'],
                   cwd=tmp_path, env=environment(dist), check=True)


def test_direct_calls(dist, tmp_path):
    compile_source(dist, tmp_path, '''
let p fmt = Printf.sprintf fmt
let b buf fmt = Printf.bprintf buf fmt
let k f fmt = Printf.ksprintf f fmt
let a fmt = Format.asprintf fmt
let f out fmt = Format.fprintf out fmt
let i fmt n = Format.pp_print_int fmt n
''')
    assert 'curry._' not in (tmp_path / 'Main.py').read_text()


@pytest.mark.parametrize('case', ['printf_basic', 'format_basic'])
def test_compiled_golden_standalone(dist, tmp_path, case):
    golden = ROOT / 'tests/golden' / case
    compile_source(dist, tmp_path, (golden / 'main.ml').read_text())
    # Start as __main__ with no PYTHONPATH; the runtime and units come from dist.
    result = subprocess.run([sys.executable, '-c',
        'import runpy; runpy.run_path(' + repr(str(tmp_path/'Main.py')) + ', run_name="__main__")'],
        cwd=dist, env=environment(dist), capture_output=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == (golden / 'expected.stdout').read_bytes()
    assert result.stderr == (golden / 'expected.stderr').read_bytes()


def test_single_domain_formatter_exit_flush(dist):
    result = subprocess.run([sys.executable, '-c', '''
import Domain, Format
Domain.before_first_spawn(lambda _: (_ for _ in ()).throw(AssertionError()))
key = Domain.DLS.new_key(None, lambda _: 1)
assert Domain.DLS.get(key) == 1
Domain.DLS.set_(key, 2)
assert Domain.DLS.get(key) == 2
Format.pp_print_string(Format.std_formatter, 'buffered until exit')
'''], cwd=dist, env=environment(dist), capture_output=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == b'buffered until exit'
    assert result.stderr == b''
