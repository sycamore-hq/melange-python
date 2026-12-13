# SPDX-License-Identifier: MIT
"""Exercise raw containment through the real frontend and generated modules."""
import os
import json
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
for code in ['', '  ', 'x = 1\ny = 2', 'x = 1', '(x = 1)', 'a; b', 'a\nb', '1\n2', "'a'\n1", "1\n'b'", 'def f(): pass', 'if True: 1', 'x: int', '(1]', '(1']:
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


# Review regressions: a payload must never capture generated code or turn the
# surrounding OCaml function into a generator.
for code in ['if False: \\', 'x = 1 \\\n', 'x = 1 \\\n   ', 'x = (1', 'x = [1', 'x = {1']:
    reject(nested(code))
for code in ['1 + \\', '1 + \\\n', '(1', '[1', '{1']:
    reject(expr(code))
for prefix in ['f', 't']:
    for code in [prefix + '"{(yield 1)}"', prefix + '"{(1]}"',
                 prefix + '"{1:{(yield 1)}}"', prefix + '"{f\"{(yield 1)}\"}"']:
        reject(expr(code))
        reject(nested('value = ' + code))
reject(expr('(yield 1)'))
for code in ['def inner(x=(yield 1)): pass',
             'def inner(x=(yield 1)):\n    pass',
             'def inner(\n    x=(yield 1)\n):\n    pass',
             'def inner(x: (yield 1)): pass',
             'def inner() -> (yield 1): pass',
             '@(yield 1)\ndef inner(): pass',
             'def inner(x=f"{(yield 1)}"): pass']:
    reject(nested(code.replace('\n', '\n')), 'context-escaping statement')
for ending in ['\n', '\r', '\r\n']:
    reject(nested(('if (\n    True\n):').replace('\n', '\n').replace('\n', ending)))
    reject(nested(('x = 1\n  x = 2').replace('\n', '\n').replace('\n', ending)))
    for prefix in ['', 'f', 't']:
        reject(expr(prefix + '"a' + ending + 'b"'), physical)

positive = r'''
[%%py.raw {raw|
  # """ in a comment is data
  λreturn = 42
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
let adjacent : string = [%py.raw {raw|'a'
'b'|raw}]
let () = assert (adjacent = "ab")
let unicode : int = [%py.raw {raw|λreturn|raw}]
let () = assert (unicode = 42)
let joined_call : int = [%py.raw {raw|dict \
(value=42)["value"]|raw}]
let () = assert (joined_call = 42)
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

for ending in ['\n', '\r\n', '\r']:
    block = """a = 1
b = 2
def add(
    a, b
):
    return a + b
x = 1 + \\
    2
if (
    True
):
    assert add(a, b) == x
assert f"{(42)=}" == '(42)=42'
def one_line(x=f"{42}"): return int(x)
assert one_line() == 42
def generator():
    yield f"{(yield 1)}"
"""
    for raw_block in [stmt(block.replace('\n', ending)),
                      '[%%py.raw ' + json.dumps(block.replace('\n', ending)) + ']']:
        source = ('let run () = let module M = struct\n' + raw_block
                  + '\nlet value : int = [%py.raw "add(a, b)"]\nend in\n'
                    'assert (M.value = 3); print_endline "ran"\nlet () = run ()\n')
        result = compile_source(source)
        assert result.returncode == 0, result.stderr
        subprocess.run(['python3', '-m', 'py_compile', 'Probe.py'], check=True)
        assert subprocess.check_output(['python3', 'Probe.py'], env=env) == b'ran\n'
# Only logical-line starts establish the dedent margin: both bracket and
# explicit continuations may begin at column zero, even in a generated scope.
margin_block = """
    def add(
        a, b
):
        return a + b
    assert add(1, 2) == 3
    value = 1 + \\
2
    assert value == 3
"""
for source in [stmt(margin_block) + '\nlet () = print_endline "ran"',
               'let run () = let module M = struct\n' + stmt(margin_block)
               + '\nend in print_endline "ran"\nlet () = run ()']:
    result = compile_source(source)
    assert result.returncode == 0, result.stderr
    subprocess.run(['python3', '-m', 'py_compile', 'Probe.py'], check=True)
    assert subprocess.check_output(['python3', 'Probe.py'], env=env) == b'ran\n'
# Header expression colons must not be mistaken for the suite delimiter.
header_blocks = [
    'if value := 42:\n    assert value == 42',
    'if lambda: 42:\n    assert True',
    'if value := 42: assert value == 42',
    'if lambda x: lambda y: x + y:\n    assert True',
    'def annotated(x: int) -> int:\n    return x\nassert annotated(42) == 42',
    'def annotated(x: int) -> lambda: int:\n    return x\nassert annotated(42) == 42',
    'def annotated(x: int) -> (lambda: int):\n    return x\nassert annotated(42) == 42',
]
for block in header_blocks:
    for source in [stmt(block) + '\nlet () = print_endline "ran"',
                   'let run () = let module M = struct\n' + stmt(block)
                   + '\nend in print_endline "ran"\nlet () = run ()']:
        result = compile_source(source)
        assert result.returncode == 0, result.stderr
        subprocess.run(['python3', '-m', 'py_compile', 'Probe.py'], check=True)
        assert subprocess.check_output(['python3', 'Probe.py'], env=env) == b'ran\n'
for header in ['if value := 42:', 'if lambda: 42:', 'if lambda x: lambda y: x + y:']:
    reject(stmt(header), 'incomplete suite')
    reject(nested(header), 'incomplete suite')
# Decorators must finish on a definition in the same payload and scope.
for block in ['@lambda fn: lambda x: 0', '@dec\n@dec',
              '@(lambda fn: lambda x: 0)\n@dec',
              '@dec\nx = 1',
              '@dec\nif True:\n    pass',
              'if True:\n    @dec\ndef f(): return 42']:
    reject(stmt(block), 'incomplete decorator sequence')
    reject(nested(block), 'incomplete decorator sequence')
reject(stmt('@lambda fn: lambda x: 0') + '\nlet add_one x = x + 1',
       'incomplete decorator sequence')
review_blocks = [
    'def dec(fn): return fn\n@dec\n# comment\n@dec\ndef f(): return 42\nassert f() == 42',
    'def dec(fn): return fn\n@dec\nclass C: value = 42\nassert C.value == 42',
    'def dec(fn): return fn\n@dec\nasync def f(): return 42',
    'if value := 42: ' + chr(92) + '\n    # comment\n    assert value == 42',
]
for block in review_blocks:
    for source in [stmt(block) + '\nlet () = print_endline "ran"',
                   'let run () = let module M = struct\n' + stmt(block)
                   + '\nend in print_endline "ran"\nlet () = run ()']:
        result = compile_source(source)
        assert result.returncode == 0, result.stderr
        subprocess.run(['python3', '-m', 'py_compile', 'Probe.py'], check=True)
        assert subprocess.check_output(['python3', 'Probe.py'], env=env) == b'ran\n'
# Every classifier must see past leading explicit joins, including @.
for prefix in [chr(92) + '\n', '  ' + chr(92) + '\n',
               (chr(92) + '\n') * 2]:
    for block, diagnostic in [('@lambda fn: lambda x: 0', 'incomplete decorator sequence'),
                              ('if True:', 'incomplete suite')]:
        reject(stmt(prefix + block), diagnostic)
        reject(nested(prefix + block), diagnostic)
    reject(stmt(prefix + '@lambda fn: lambda x: 0') + '\nlet add_one x = x + 1',
           'incomplete decorator sequence')
    for keyword in ['return 1', 'yield 1', 'break', 'continue', 'global x', 'nonlocal x']:
        reject(stmt(prefix + keyword), 'context-escaping statement')
        reject(nested(prefix + keyword), 'context-escaping statement')
joined_blocks = [
    'def dec(fn): return fn\n' + chr(92) + '\n@dec\ndef f(): return 42\nassert f() == 42',
    chr(92) + '\ndef f():\n    return 42\nassert f() == 42',
    chr(92) + '\nif value := 42:\n    assert value == 42',
    chr(92) + '\nclass C: value = 42\nassert C.value == 42',
    chr(92) + '\nasync def f(): return 42',
]
for block in joined_blocks:
    for source in [stmt(block) + '\nlet () = print_endline "ran"',
                   'let run () = let module M = struct\n' + stmt(block)
                   + '\nend in print_endline "ran"\nlet () = run ()']:
        result = compile_source(source)
        assert result.returncode == 0, result.stderr
        subprocess.run(['python3', '-m', 'py_compile', 'Probe.py'], check=True)
        assert subprocess.check_output(['python3', 'Probe.py'], env=env) == b'ran\n'
print('raw Python lexical, placement, indentation, and execution checks passed')
