#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Force each Python cram alias and collect real per-file results separately."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from suite_report import blackbox_inventory

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '_build/melange-suite/blackbox-results.json')
    parser.add_argument('--python', default=os.environ.get('MELANGE_PYTHON_BIN', 'python3'))
    args = parser.parse_args(argv)
    run_id = uuid.uuid4().hex
    rows = []
    for entry in blackbox_inventory():
        start = time.monotonic()
        completed = subprocess.run(['dune', 'build', '@tests/blackbox-py/' + Path(entry['path']).stem,
                                    '--force', '--cache=disabled'], cwd=ROOT, capture_output=True, text=True,
                                   env=dict(os.environ, MELANGE_PYTHON_BIN=args.python,
                                            MELANGE_BLACKBOX_RUN_ID=run_id))
        row = dict(entry, status='pass' if completed.returncode == 0 else 'fail',
                   exit_code=completed.returncode, duration_ms=round((time.monotonic()-start)*1000),
                   diagnostic=completed.stdout + completed.stderr)
        rows.append(row)
        print(f'{row["status"]}: {row["path"]}', flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dict(schema_version=1, results=rows), indent=2) + '\n')
    return int(any(r['status'] != 'pass' for r in rows))


if __name__ == '__main__':
    sys.exit(main())
