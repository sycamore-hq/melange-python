#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Load the Dune-built suite report and supply its Python FFI adapters."""

from importlib import import_module
from pathlib import Path
import sys


def add_path_argument(parser, flag, default):
    parser.add_argument(flag, type=Path, default=default)


def add_switch(parser, flag):
    parser.add_argument(flag, action='store_true')


def mkdir_parents(path):
    path.mkdir(parents=True, exist_ok=True)


def is_input_error(error):
    return isinstance(error, (OSError, ValueError, KeyError, TypeError))


ROOT = Path(__file__).resolve().parents[2]


def load():
    build = ROOT / '_build/default'
    dist = build / 'dogfood/suite_report/dist'
    if not (dist / 'Suite_report.py').is_file():
        sys.exit('Build the report with dune build @dogfood/suite_report/py')
    sys.path[:0] = [str(path) for path in (dist, build / 'stdlib-py/dist', build / 'lib/py')]
    return call(import_module, 'Suite_report')


def call(function, *args):
    from melange_runtime.caml_exceptions import CamlError, PY_EXN_ERROR_ID

    try:
        return function(*args)
    except CamlError as error:
        if error.value["MEL_EXN_ID"] is PY_EXN_ERROR_ID:
            raise error.value["_1"] from None
        raise


if __name__ == '__main__':
    sys.modules["suite_report"] = sys.modules[__name__]
    sys.exit(call(load().main, str(ROOT)))
