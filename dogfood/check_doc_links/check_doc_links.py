#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Load the Dune-built link checker and supply its Python FFI adapters."""

from importlib import import_module
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]


def add_path_argument(parser, flag, default):
    parser.add_argument(flag, type=Path, default=default)


def load():
    build = ROOT / '_build/default'
    dist = build / 'dogfood/check_doc_links/dist'
    if not (dist / 'Doc_links.py').is_file():
        sys.exit('Build the checker with dune build @dogfood/check_doc_links/py')
    sys.path[:0] = [str(dist), str(build / 'stdlib-py/dist')]
    return call(import_module, 'Doc_links')


def call(function, *args):
    from melange_runtime.caml_exceptions import CamlError, PY_EXN_ERROR_ID

    try:
        return function(*args)
    except CamlError as error:
        if error.value['MEL_EXN_ID'] is PY_EXN_ERROR_ID:
            raise error.value['_1'] from None
        raise


if __name__ == '__main__':
    sys.modules['check_doc_links'] = sys.modules[__name__]
    sys.exit(call(load().main, ROOT))
