# SPDX-License-Identifier: MIT
"""Generate the selected Stdlib's pre-codegen Lambda runtime inventory."""
import argparse
from collections import defaultdict
import os
import re
from pathlib import Path
import shlex
import subprocess
import tempfile

from stdlib_py import BOOTSTRAP, ROOT, prepare, selected


def run(*args, **kwargs):
    result = subprocess.run(*args, text=True, capture_output=True, **kwargs)
    if result.returncode:
        raise RuntimeError(f'{shlex.join(args[0])} failed:\n{result.stdout}{result.stderr}')
    return result


def collect(build_dir=None):
    command = ['dune', 'build']
    if build_dir is not None:
        command += ['--build-dir', str(build_dir)]
    run(command + ['compiler/bin/melc_main.exe', '@stdlib-py/cmi'], cwd=ROOT)
    build = (Path(build_dir) if build_dir else ROOT / '_build') / 'default'
    compiler = build / 'compiler/bin/melc_main.exe'
    dist = build / 'stdlib-py/dist'
    rows = defaultdict(set)
    units = sorted(selected())
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        for stem in units:
            source = temp / f'{stem}.ml'
            prepare(stem, 'ml', source)
            output = temp / 'inventory.tsv'
            flags = ['-nostdlib', '-nopervasives', '-no-alias-deps',
                     '-nolabels', '-w', '-9-49-106']
            if stem not in BOOTSTRAP:
                flags += ['-open', 'Stdlib']
            run([str(compiler), '--target', 'python',
                 '--cmi-file', str(dist / f'{stem}.cmi'), *flags,
                 '-I', str(dist), '-c', str(source)], cwd=temp,
                env=dict(os.environ, MELANGELIB='',
                         MELANGE_INTERNAL_RUNTIME_PRIMS=str(output)))
            for line in output.read_text().splitlines():
                kind, name, status, target = line.split('\t')
                rows[kind, name, status, target].add(stem[0].upper() + stem[1:])
    return rows, [s[0].upper() + s[1:] for s in units]


def planned(name):
    # Ownership/placement for missing helpers is a plan, not a dispatch table.
    # Keep all support decisions exclusively in the compiler probe above.
    if name == 'caml_string_of_int':
        return 'caml_format', 'NAT-810'
    if name == 'caml_string_hash':
        return 'caml_hash', 'NAT-807'
    if name.startswith(('caml_string_', 'caml_bytes_', 'caml_blit_', 'caml_create_bytes',
                        'caml_fill_bytes')):
        return ('caml_bytes' if 'bytes' in name or 'blit' in name else 'caml_string'), 'NAT-806'
    if name in {'caml_equal', 'caml_notequal', 'caml_compare', 'caml_lessthan',
                'caml_lessequal', 'caml_greaterthan', 'caml_greaterequal'}:
        return 'caml_compare', 'NAT-807'
    if 'hash' in name:
        return 'caml_hash', 'NAT-807'
    if name.startswith(('caml_array_', 'caml_floatarray_', 'caml_make_vect')):
        return 'caml_array', 'NAT-808'
    if name.startswith(('caml_int64_', 'caml_int32_', 'caml_nativeint_')) and not any(
            part in name for part in ('format', 'of_string')):
        return ('caml_int64' if name.startswith('caml_int64_') else 'caml_int32'), 'NAT-808'
    if name.startswith(('caml_sys_', 'caml_install_signal', 'caml_runtime_',
                        'caml_ml_enable_runtime', 'caml_ml_runtime')):
        return 'caml_sys', 'NAT-809'
    if name == 'caml_ml_debug_info_status':
        return 'caml_exceptions', 'NAT-812'
    if name.startswith(('caml_ml_', 'caml_input_', 'caml_output_', 'caml_print_', 'caml_prerr_')):
        return 'caml_io', 'NAT-809'
    if any(part in name for part in ('format', 'of_string', 'string_of_int')):
        return 'caml_format', 'NAT-810'
    if 'float' in name:
        return 'caml_float', 'NAT-810'
    if 'lazy' in name:
        return 'caml_lazy', 'NAT-812'
    if name == 'caml_obj_dup':
        return 'caml_block', 'NAT-812'
    if name == 'caml_random_seed_digest':
        return 'caml_random', 'NAT-813'
    return 'caml_exceptions', 'NAT-812'


def render(rows, units):
    groups = defaultdict(list)
    outcomes = defaultdict(set)
    for (kind, name, status, target), callers in sorted(rows.items()):
        if kind != 'Pccall':
            continue
        outcomes[name].add(status)
        module, issue = planned(name)
        if status == 'implemented':
            actual = re.search(r'(caml_\w+)\.', target)
            if actual:
                module = actual[1]
                issue = {
                    'caml_string': 'NAT-806', 'caml_bytes': 'NAT-806',
                    'caml_compare': 'NAT-807', 'caml_hash': 'NAT-807',
                    'caml_int32': 'NAT-808', 'caml_int64': 'NAT-808',
                    'caml_array': 'NAT-808', 'caml_sys': 'NAT-809',
                    'caml_io': 'NAT-809', 'caml_float': 'NAT-810',
                    'caml_format': 'NAT-810',
                }.get(module, 'NAT-812')
            elif '_mel_stdlib.' in target:
                module, issue = 'shim.Stdlib', 'NAT-812'
                target = target.replace('_mel_stdlib.', 'melange_runtime.shim.Stdlib.')
            else:
                module, issue = 'inline Python', 'NAT-812'
        # Actual lowering expressions include the exact runtime symbol (or
        # inline Python expression); missing symbols retain their dispatch name
        # until the owning runtime issue chooses the final helper spelling.
        destination = target if status == 'implemented' else f'{module}.{name} (planned)'
        groups[module, issue].append(
            f'| `{name}` | {status} | `{destination}` | {", ".join(sorted(callers))} |')
    # Count each name once. A name with both successful and rejected arities
    # needs work, so classify it as missing while retaining all outcome rows.
    calls = len(outcomes)
    implemented = sum(statuses == {'implemented'} for statuses in outcomes.values())
    lines = ['<!-- SPDX-License-Identifier: MIT -->', '# Python Stdlib runtime primitives', '',
             'Generated by `scripts/runtime_prims.py`; do not edit.', '',
             f'{len(units)} selected units; {calls} unique Lambda Pccall names: '
             f'{implemented} implemented, {calls - implemented} missing.', '',
             'Collected after typechecking and Translmod, before Lambda simplification or',
             'Python code generation. Non-emitting units and compiler-synthesized calls are',
             'included, preserving raw names and runtime dispatch names introduced by Lam_convert.',
             'Unused external declarations are not calls. The summary counts distinct names;',
             'a name with mixed implemented/missing outcomes counts as missing, with all',
             'outcome rows retained below. Implemented means the',
             'real Lambda conversion / Python lowerer accepts the call; it does not mean',
             'the enclosing unit can emit or run. Targets show the actual lowering expression',
             'with inert operands. Missing helper names below are proposed symbols, not existing APIs.',
             'Runtime modules live under `runtime/python/melange_runtime/`.',
             '', '## Units covered', '', ', '.join(units), '']
    for (module, issue), entries in sorted(groups.items()):
        lines += [f'## {module} — {issue}', '',
                  '| Pccall name | Status | Runtime symbol / lowering | Calling units |',
                  '| --- | --- | --- | --- |', *entries, '']
    lines += ['## Other Lambda primitives (secondary inventory)', '',
              'These are not Pccall dispatch names. Status probes the same real conversion',
              'and lowering with inert operands. A primitive can have several shapes;',
              'a supported shape does not establish support for every operand type or enclosing unit.',
              'Global loads/stores are compiler-managed rather than runtime calls.', '',
              '| Lambda primitive | Status | Calling units |', '| --- | --- | --- |']
    secondary = defaultdict(set)
    for (kind, name, status, _), callers in rows.items():
        if kind == 'Lambda':
            secondary[name, status].update(callers)
    lines += [f'| `{name}` | {status} | {", ".join(sorted(callers))} |'
              for (name, status), callers in sorted(secondary.items())]
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/runtime-prims.md')
    parser.add_argument('--build-dir', type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    if args.build_dir:
        args.build_dir = args.build_dir.resolve()
    expected = render(*collect(args.build_dir))
    if args.check:
        if not args.output.exists() or args.output.read_bytes() != expected.encode():
            command = ['python3', str(Path(__file__).resolve()), '--output', str(args.output)]
            if args.build_dir:
                command += ['--build-dir', str(args.build_dir)]
            parser.exit(1, 'Runtime primitive report is missing or stale. Repair with:\n'
                        + shlex.join(command) + '\n')
    else:
        args.output.write_text(expected)


if __name__ == '__main__':
    main()
