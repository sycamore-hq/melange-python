# SPDX-License-Identifier: MIT
"""The runtime census must survive unsupported codegen and fresh checkouts."""
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/runtime_prims.py'


def generate(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True)


def test_inventory_fresh_build_determinism_and_repair(tmp_path):
    # Use neither the repository's build outputs nor pre-existing interfaces.
    output = tmp_path / "report with spaces; quote's.md"
    build = tmp_path / 'fresh-build'
    args = ['--output', output, '--build-dir', build]
    first = generate(*args)
    assert first.returncode == 0, first.stderr
    expected = output.read_bytes()
    assert expected == (ROOT / 'docs/runtime-prims.md').read_bytes()
    assert generate(*args).returncode == 0
    assert output.read_bytes() == expected
    assert generate(*args, '--check').returncode == 0
    for mutation in ('stale', 'missing'):
        if mutation == 'stale':
            output.write_text('stale\n')
        else:
            output.unlink()
        result = generate(*args, '--check')
        assert result.returncode != 0
        command = result.stderr.split('Repair with:\n', 1)[1].strip()
        # Exercise the exact printed command under dash on Ubuntu.
        repaired = subprocess.run(command, shell=True, executable=shutil.which('dash') or '/bin/sh',
                                  cwd=tmp_path, capture_output=True, text=True)
        assert repaired.returncode == 0, repaired.stderr
        assert generate(*args, '--check').returncode == 0
        assert output.read_bytes() == expected


def test_non_emitting_units_and_synthesized_calls():
    text = (ROOT / 'docs/runtime-prims.md').read_text()
    rows = {name: (status, callers.split(', ')) for name, status, callers in re.findall(
        r'^\| `([^`]+)` \| (implemented|missing) \| .*? \| (.*?) \|$', text, re.M)}
    for primitive, unit in [
        ('caml_ml_open_descriptor_in', 'Stdlib'),
        ('caml_sys_os_type', 'Sys'),
        ('caml_floatarray_create', 'Float'),
        ('caml_hash', 'Hashtbl'),
        ('caml_exn_to_string', 'Printexc'),
        ('caml_format_float', 'CamlinternalFormat'),
        ('caml_random_seed_digest', 'Random'),
        ('caml_equal', 'Array'), ('caml_compare', 'Hashtbl'),
        ('caml_lessthan', 'Format'),
    ]:
        assert unit in rows[primitive][1]
    assert rows['caml_equal'][0] == 'implemented'
    assert rows['caml_format_float'][0] == 'implemented'
    assert "| `Pbswap16 (bswap16)` | implemented |" in text
    for primitive in ('Pmakearray', 'Paddbint', 'Pbbswap'):
        assert re.search(r'\| `' + primitive + r'(?: \(.*?\))?` \| implemented \|', text)
    for name, status, callers in [
        ('caml_int_compare', 'implemented', ['Bool', 'Int', 'Uchar']),
        ('caml_float_compare', 'implemented', ['Float']),
        ('caml_int32_compare', 'implemented', ['Int32']),
        ('caml_int64_compare', 'implemented', ['Int64']),
    ]:
        assert rows[name] == (status, callers)
    assert rows['caml_string_equal'][0] == 'implemented'
    # Exception-pattern conversion rewrites #extension_slot_eq to a real
    # caml_string_equal dispatch, beyond String's explicit external calls.
    assert set(rows['#extension_slot_eq'][1]) <= set(rows['caml_string_equal'][1])
    assert {'Array', 'String'} <= set(rows['caml_string_equal'][1])
    assert len(rows) == 104
    assert all(status == "implemented" for status, _ in rows.values())


def test_committed_report_check():
    result = generate('--check')
    assert result.returncode == 0, result.stderr


def test_internal_hook_is_python_only(tmp_path):
    import os
    subprocess.run(['dune', 'build', 'compiler/bin/melc_main.exe'],
                   cwd=ROOT, check=True)
    compiler = ROOT / '_build/default/compiler/bin/melc_main.exe'
    source = tmp_path / 'probe.ml'
    source.write_text('let value = 42\n')
    inventory = tmp_path / 'inventory.tsv'
    environment = dict(os.environ, MELANGELIB='',
                       MELANGE_INTERNAL_RUNTIME_PRIMS=str(inventory))
    for target, suffix in [('python', 'py'), ('js', 'js')]:
        output = tmp_path / f'Probe.{suffix}'
        subprocess.run([str(compiler), '--target', target, '-nostdlib',
                        '-nopervasives', '-o', str(output), str(source)],
                       cwd=tmp_path, env=environment, check=True)
        if target == 'python':
            assert inventory.exists()
            assert not output.exists()
            inventory.unlink()
        else:
            assert output.exists()
            assert not inventory.exists()
    environment.pop('MELANGE_INTERNAL_RUNTIME_PRIMS')
    output = tmp_path / 'Probe.py'
    subprocess.run([str(compiler), '--target', 'python', '-nostdlib',
                    '-nopervasives', '-o', str(output), str(source)],
                   cwd=tmp_path, env=environment, check=True)
    assert output.exists()


def test_distinct_names_with_mixed_arity_outcomes(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    from runtime_prims import render
    rows = {
        ('Pccall', 'caml_eq_float', 'implemented', '0 == 0'): {'Binary'},
        ('Pccall', 'caml_eq_float', 'missing', '-'): {'Unary'},
    }
    report = render(rows, ['Binary', 'Unary'])
    assert '1 unique Lambda Pccall names: 0 implemented, 1 missing.' in report
    assert '| `caml_eq_float` | implemented | `0 == 0` | Binary |' in report
    assert '| `caml_eq_float` | missing |' in report
    assert '| Unary |' in report


def test_runtime_module_ownership(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    from runtime_prims import planned
    assert planned('caml_ml_debug_info_status') == ('caml_exceptions', 'NAT-812')
    for name in ('caml_ml_runtime_warnings_enabled', 'caml_ml_enable_runtime_warnings'):
        assert planned(name) == ('caml_sys', 'NAT-809')
    assert planned('caml_ml_output') == ('caml_io', 'NAT-809')
    text = (ROOT / 'docs/runtime-prims.md').read_text()
    exceptions = text.split('## caml_exceptions — NAT-812', 1)[1].split('## ', 1)[0]
    assert '| `caml_exn_slot_id` | implemented |' in exceptions
    assert 'caml_ml_debug_info_status' not in exceptions  # reduced bootstrap API
