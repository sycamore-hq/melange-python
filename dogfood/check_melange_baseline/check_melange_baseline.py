#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Load the Dune-built baseline checker and supply its Python FFI adapters."""

from pathlib import Path
import sys


# These operations cross the FFI boundary with a Python keyword argument or
# Python exception hierarchy test.
def add_update_argument(parser):
    parser.add_argument('--update', action='store_true',
                        help='merge new passes; retain failures and missing entries')


def is_input_error(error):
    return isinstance(error, (OSError, ValueError, KeyError, TypeError))


def run(root):
    build = Path(__file__).resolve().parents[2] / '_build/default'
    dist = build / 'dogfood/check_melange_baseline/dist'
    if not (dist / 'Check_baseline.py').is_file():
        sys.exit('Build the checker with dune build @dogfood/check_melange_baseline/py')
    sys.path[:0] = [str(path) for path in (dist, build / 'stdlib-py/dist', build / 'lib/py')]
    from melange_runtime.caml_exceptions import CamlError, PY_EXN_ERROR_ID

    try:
        from Check_baseline import main
        return main(str(root))
    except CamlError as error:
        if error.value["MEL_EXN_ID"] is PY_EXN_ERROR_ID:
            # Preserve Python's diagnostic and suppress the FFI wrapper.
            raise error.value["_1"] from None
        raise


if __name__ == '__main__':
    sys.modules["check_melange_baseline"] = sys.modules[__name__]
    sys.exit(run(Path(__file__).resolve().parents[2]))
