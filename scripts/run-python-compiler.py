#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Resolve Dune's relative build paths before the driver reads MELANGELIB."""
import os
from pathlib import Path
import sys

os.environ['MELANGELIB'] = os.pathsep.join(
    str(Path(path).resolve()) for path in os.environ['MELANGELIB'].split(os.pathsep))
os.execv(sys.argv[1], sys.argv[1:])
