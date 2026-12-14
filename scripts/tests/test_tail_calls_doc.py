# SPDX-License-Identifier: MIT
"""Check linked guarantees and execute the published accumulator rewrite."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / 'docs/tail-calls.md'
CASES = [
    'Self tail calls', 'Parameter swaps and dependent arguments',
    'Loop-body closure capture isolation (NAT-780)', 'Local `let rec` accumulators',
    'Mutual tail calls in one `let rec`', 'Mixed-arity cycles', 'Disjoint SCCs',
    'Self-edges inside a mutual SCC', 'Callable wrappers preserving original arity',
    'Reserved `_mel_py_tco_*` helper namespace', 'Boolean tail positions',
    'Match branches and static exit handlers',
    'Sequence, `if`/`else`, and local `let` bodies',
]


def test_header_and_relative_links():
    document = DOC.read_text()
    assert document.startswith('<!-- SPDX-License-Identifier: MIT -->')
    links = re.findall(r'\]\(([^)]+)\)', document)
    assert links
    for target in links:
        if '://' not in target:
            assert (DOC.parent / target.split('#')[0]).is_file(), target


@pytest.mark.parametrize('case', CASES)
def test_each_guarantee_links_to_tco_test(case):
    rows = [line for line in DOC.read_text().splitlines()
            if line.startswith('| ' + case + ' |')]
    assert len(rows) == 1, case
    links = re.findall(r'\]\((\.\./tests/tco/[^)]+\.ml)\)', rows[0])
    assert links, case
    for target in links:
        assert (DOC.parent / target).is_file(), target


def test_published_rewrite(tmp_path):
    document = DOC.read_text()
    blocks = []
    for name in ('before', 'after'):
        marker = f'<!-- example: {name} -->\n```ocaml\n'
        assert document.count(marker) == 1
        blocks.append(document.split(marker)[1].split('```', 1)[0])
    source = '\n'.join(blocks) + '''
let () =
  assert (sum 10 = 55);
  assert (sum_tail 10 = 55);
  assert ((try ignore (sum 100000); false with Stack_overflow -> true));
  assert (sum_tail 100000 = 705082704)
'''
    (tmp_path / 'main.ml').write_text(source)
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)

    def run(command, cwd=ROOT):
        result = subprocess.run(command, cwd=cwd, env=env, text=True,
                                capture_output=True, timeout=600)
        assert result.returncode == 0, result.stdout + result.stderr
        return result

    run(['dune', 'build', '@stdlib-py/prelude', 'compiler/bin/melpy_main.exe'])
    build = ROOT / '_build/default'
    env['MELANGELIB'] = str(build / 'stdlib-py/dist')
    run([str(build / 'compiler/bin/melpy_main.exe'), '--target', 'python',
         '-o', 'Main.py', 'main.ml'], tmp_path)
    for path in (build / 'stdlib-py/dist').glob('*.py'):
        shutil.copyfile(path, tmp_path / path.name)
    run([sys.executable, str(ROOT / 'scripts/install-python-runtime.py'),
         str(ROOT / 'runtime/python/melange_runtime'), str(tmp_path)])
    # Trace generated loop lines to measure depth throughout both runs.
    result = run([sys.executable, '-c', '''
import sys
limit = sys.getrecursionlimit()
import Main
assert sys.getrecursionlimit() == limit
samples = []
def trace(frame, event, arg):
    if event == 'line' and frame.f_code.co_name.endswith('_loop') and frame.f_globals is Main.__dict__:
        depth = 0
        while frame is not None:
            depth += 1
            frame = frame.f_back
        samples.append(depth)
    return trace
sys.settrace(trace)
try:
    assert Main.sum_tail(10) == 55
    assert Main.sum_tail(100000) == 705082704
finally:
    sys.settrace(None)
assert len(samples) > 100000
assert min(samples) == max(samples), samples[:10]
assert sys.getrecursionlimit() == limit
print('tail-call rewrite: OK')
'''], tmp_path)
    assert result.stdout == 'tail-call rewrite: OK\n'
