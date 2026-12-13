# SPDX-License-Identifier: MIT
"""Check both conditional forms in the real golden case's generated Python."""
import ast
import sys
from pathlib import Path

program = ast.parse(Path(sys.argv[1]).read_text())
assert any(isinstance(node, ast.IfExp) for node in ast.walk(program))


def assigned_temps(statements):
    return {
        target.id
        for statement in statements
        if isinstance(statement, ast.Assign)
        for target in statement.targets
        if isinstance(target, ast.Name) and target.id.startswith("_mel_tmp_")
    }


assert any(
    assigned_temps(node.body) & assigned_temps(node.orelse)
    for node in ast.walk(program)
    if isinstance(node, ast.If)
), "effectful value conditional must assign a shared result temporary"
print("pure IfExp and effectful If result temporary verified")
