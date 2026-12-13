#!/usr/bin/env python3
# Copyright (c) 2026 Nathan Sculli. MIT; see ../LICENSE.
"""Verify imported sources, including every approved upstream JavaScript file."""
from hashlib import sha256
from pathlib import Path

root = Path(__file__).resolve().parent.parent
compiler = root / 'compiler'
modified = {
    line for line in (compiler / 'UPSTREAM-CHANGES.txt').read_text().splitlines()
    if line and not line.startswith('#')
}
count = 0
for line in (compiler / 'UPSTREAM-FILES.sha256').read_text().splitlines():
    expected, name = line.split('  ', 1)
    path = compiler / name
    if not path.is_file():
        raise SystemExit(f'Missing imported source: {name}')
    if name in modified and path.suffix not in {'.js', '.mjs', '.cjs'}:
        continue
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise SystemExit(f'Changed upstream source without recorded patch: {name}')
    count += 1
print(f'check-upstream: ok ({count} unchanged imported files)')
