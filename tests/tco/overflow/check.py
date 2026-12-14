# SPDX-License-Identifier: MIT
"""Check isolated generated imports, execution, and process-boundary reporting."""
import contextlib
import importlib
import io
from pathlib import Path
import subprocess
import sys

initial_limit = sys.getrecursionlimit()
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
importlib.import_module('melange_runtime')
assert sys.getrecursionlimit() == initial_limit
importlib.import_module('Stdlib')
assert sys.getrecursionlimit() == initial_limit
main = importlib.import_module('Main')
assert sys.getrecursionlimit() == initial_limit
output = io.StringIO()
with contextlib.redirect_stdout(output):
    main.run(None)
assert output.getvalue() == 'overflow\n', output.getvalue()
assert sys.getrecursionlimit() == initial_limit

# Imported OCaml code leaves the Python host's hooks and exceptions alone.
hook = sys.excepthook
try:
    main.direct(100000)
except RecursionError:
    pass
else:
    raise AssertionError('host must see RecursionError')
assert sys.excepthook is hook
assert sys.getrecursionlimit() == initial_limit
result = subprocess.run([sys.executable, str(Path(sys.argv[1]) / 'Uncaught.py')],
                        text=True, capture_output=True)
assert result.returncode == 2, result
assert result.stdout == '', result.stdout
assert result.stderr == 'Fatal error: exception Stack_overflow\n', result.stderr
print('overflow')
