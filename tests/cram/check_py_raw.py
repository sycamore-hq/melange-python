# SPDX-License-Identifier: MIT
"""Exercise raw containment through the real frontend and generated modules."""
import os
from pathlib import Path
import subprocess


def compile_source(source, suffix='ml'):
    Path('probe.mli').unlink(missing_ok=True)
    path = Path('probe.' + suffix)
    path.write_text('(* SPDX-License-Identifier: MIT *)\n' + source)
    return subprocess.run(['melpy', '-ppx', 'melppx', '--target', 'python',
                           '-o', 'Probe.py', str(path)], capture_output=True, text=True)


def reject(source, diagnostic=None, suffix='ml'):
    result = compile_source(source, suffix)
    assert result.returncode != 0, source
    assert 'File "probe.' in result.stderr, (source, result.stderr)
    assert 'line' in result.stderr, result.stderr
    if diagnostic:
        assert 'py.raw: ' + diagnostic in result.stderr, result.stderr


def expr(code):
    return 'let value : int = [%py.raw {raw|' + code + '|raw}]'


def stmt(code):
    return '[%%py.raw {raw|' + code + '|raw}]'


def nested(code):
    return 'let run () = let module M = struct\n' + stmt(code) + '\nend in ()\nlet () = run ()'


triple = 'triple-quoted string literals are not supported in v0.1.0'
physical = 'string literals spanning physical lines are not supported in v0.1.0'
for token in ['"""a\nb"""', "'''single'''", 'r"""a"""', 'b"""a"""',
              "f'''a'''", 'Fr"""a"""']:
    for form in [expr, lambda x: stmt('value = ' + x), lambda x: nested('value = ' + x)]:
        reject(form(token), triple)
for token in ['"a\\\nb"', 'f"{(\n    42\n)=}"', 't"{(\n    42\n)=}"']:
    for form in [expr, lambda x: stmt('value = ' + x), lambda x: nested('value = ' + x)]:
        reject(form(token), physical)
for code in ['', '  ', 'x = 1\ny = 2', 'x = 1', '(x = 1)', 'a; b', 'a\nb', 'def f(): pass', 'if True: 1', 'x: int', '(1]', '(1']:
    reject(expr(code))
for code in ['if True:', 'x = 1\n  x = 2', 'if True:\n\tx = 1',
             'if True:\n    x = 1\n  x = 2']:
    reject(stmt(code))
reject(nested('value = (\n    yield 1\n)'), 'context-escaping statement')
for word in ['return', 'yield', 'break', 'continue', 'global x', 'nonlocal x']:
    reject(stmt(word), 'context-escaping statement')
    reject(nested(word), 'context-escaping statement')
    reject(nested('if True:\n    ' + word), 'context-escaping statement')
for source, suffix in [('val x : [%py.raw "int"]', 'mli'),
                       ('type t = [%py.raw "int"]', 'ml'),
                       ('let [%py.raw "x"] = 1', 'ml'),
                       ('module type S = sig [%%py.raw "x = 1"] end', 'ml')]:
    reject(source, suffix=suffix)

# The OCaml parser rejects a structure extension in a value slot before PPX.
assert compile_source('let x = [%%py.raw "x = 1"]').returncode != 0

positive = r'''
[%%py.raw {raw|
  # """ in a comment is data
  value = "a\nb"
  assert value == chr(97) + chr(10) + chr(98)
  assert "\"\"\"" == '"' * 3
  assert f"{(42)=}" == '(42)=42'
  def helper():
      for i in range(2):
          if i:
              break
          continue
      return 42
  assert helper() == 42
|raw}]
let text : string = [%py.raw {raw|"a\nb"|raw}]
let () = assert (text = "a\nb")
let keyword : int = [%py.raw {raw|dict(value=42)["value"]|raw}]
let () = assert (keyword = 42)
let formatted : string = [%py.raw {raw|f"{(42)=}"|raw}]
let () = assert (formatted = "(42)=42")
let quotes : string = [%py.raw {raw|"\"\"\"" # """ is a comment
|raw}]
let () = assert (quotes = "\"\"\"")
let n : int = [%py.raw {raw|1 +
  2 # comment at the end
|raw}]
let () = assert (n = 3)
let run flag =
  if flag then (
    let module M = struct
      [%%py.raw {raw|
          def nested_helper():
              return "a\nb"
          if True:
              assert nested_helper() == "a\nb"
          assert f"{(42)=}" == '(42)=42'
      |raw}]
      let value : string = [%py.raw {raw|"a\nb"|raw}]
    end in
    assert (M.value = "a\nb"))
let () = run true
'''
result = compile_source(positive)
assert result.returncode == 0, result.stderr
subprocess.run(['python3', '-m', 'py_compile', 'Probe.py'], check=True)
env = dict(os.environ)
env.pop('PYTHONPATH', None)
subprocess.run(['python3', 'Probe.py'], env=env, check=True)
print('raw Python lexical, placement, indentation, and execution checks passed')
