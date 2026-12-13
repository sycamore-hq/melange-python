#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Install runtime Python sources into an output root, replacing stale files.

Dune callers must depend on this script and (source_tree <runtime source>),
and own the output directory target. Run init-python-package.py separately
when the output root should also be importable as a Python package.
"""
import argparse
from pathlib import Path
import shutil
import tempfile


def install_runtime(source: Path, output: Path) -> None:
    source = source.resolve()
    target = output.absolute() / 'melange_runtime'
    if not (source / '__init__.py').is_file():
        raise ValueError(f'Runtime source has no __init__.py: {source}')
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise ValueError(f'Runtime target is not a directory: {target}')
    if target.resolve() == source or source.is_relative_to(target.resolve()):
        raise ValueError('Runtime source must be outside the target directory')
    output.mkdir(parents=True, exist_ok=True)
    # Stage before replacing so a failed copy leaves the previous runtime intact.
    with tempfile.TemporaryDirectory(prefix='.runtime-', dir=output) as temporary:
        staged = Path(temporary) / 'melange_runtime'
        staged.mkdir()
        for path in sorted(source.rglob('*.py')):
            relative = path.relative_to(source)
            if any(part in ('__pycache__', 'tests') for part in relative.parts):
                continue
            if path.name.startswith('test_') or path.name.endswith('_test.py'):
                continue
            destination = staged / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, destination)
        if target.exists():
            shutil.rmtree(target)
        staged.rename(target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        install_runtime(args.source, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')
