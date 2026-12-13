#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Create a Python package marker without replacing an existing initializer."""
import argparse
from pathlib import Path


def init_package(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    try:
        with (directory / '__init__.py').open('x', encoding='utf-8') as marker:
            marker.write('# SPDX-License-Identifier: MIT\n"""Generated Python package."""\n')
    except (FileExistsError, IsADirectoryError):
        marker_path = directory / '__init__.py'
        if not marker_path.is_file():
            raise ValueError(f"Package initializer is not a regular file: {marker_path}") from None


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    try:
        init_package(parser.parse_args().directory)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
