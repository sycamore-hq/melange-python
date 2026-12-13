#!/usr/bin/env python3
# Copyright (c) 2026 Nathan Sculli. MIT; see ../LICENSE.
"""Verify imported sources and exact tracked/approved/hashed JavaScript coverage."""
from hashlib import sha256
from pathlib import Path
import subprocess


def is_javascript(name):
    return name.endswith(('.js', '.mjs', '.cjs'))


def check(root):
    compiler = root / 'compiler'
    modified = {
        line for line in (compiler / 'UPSTREAM-CHANGES.txt').read_text().splitlines()
        if line and not line.startswith('#')
    }
    manifest = {}
    for line in (compiler / 'UPSTREAM-FILES.sha256').read_text().splitlines():
        expected, name = line.split('  ', 1)
        if name in manifest:
            raise SystemExit(f'Duplicate upstream manifest path: {name}')
        manifest[name] = expected

    # Enumerate without a shell pipeline: a Git error must fail the check.
    files = subprocess.run(
        ['git', 'ls-files', '-z'], cwd=root, check=True, capture_output=True
    ).stdout.decode().split('\0')
    tracked = {name for name in files if is_javascript(name)}
    approved = {
        line for line in (root / 'scripts/js-allowlist.txt').read_text().splitlines()
        if line and not line.startswith('#')
    }
    hashed = {
        'compiler/' + name for name in manifest if is_javascript(name)
    }
    for label, paths in [('allowlist', approved), ('hash manifest', hashed)]:
        if paths != tracked:
            raise SystemExit(
                f'JavaScript path-set mismatch ({label} vs tracked): '
                f'missing={sorted(tracked - paths)}, extra={sorted(paths - tracked)}'
            )

    count = 0
    for name, expected in manifest.items():
        path = compiler / name
        if not path.is_file():
            raise SystemExit(f'Missing imported source: {name}')
        if name in modified and not is_javascript(name):
            continue
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise SystemExit(f'Changed upstream source without recorded patch: {name}')
        count += 1
    print(f'check-upstream: ok ({count} unchanged imported files)')


if __name__ == '__main__':
    check(Path(__file__).resolve().parent.parent)
