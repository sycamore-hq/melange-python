# SPDX-License-Identifier: MIT
import gc
from pathlib import Path
import weakref

import pytest

from melange_runtime import caml_exceptions as exn, caml_int32, caml_ffi
from melange_runtime.caml_block import Block


@pytest.mark.parametrize('name', [
    'Not_found', 'Failure', 'Invalid_argument', 'Division_by_zero', 'End_of_file',
    'Match_failure', 'Assert_failure', 'Stack_overflow', 'Sys_error',
])
def test_predefined(name):
    value = getattr(exn, name)
    assert isinstance(value, Block)
    assert value == {'MEL_EXN_ID': name}
    assert value.ocaml_fields == ('MEL_EXN_ID',)
    assert value.ocaml_tag == 0
    error = exn.CamlError(value)
    assert error.value is value
    assert error.exn is value
    assert exn.internal_to_ocaml_exception(error) is value
    assert exn.internal_to_ocaml_exception(value) is value


def test_generative_ids():
    first = exn.create('Test.Unique')
    second = exn.create('Test.Unique')
    other = exn.create('Test.Other')
    assert first != second != other
    assert exn.constructor_id(first) < exn.constructor_id(second) < exn.constructor_id(other)


def test_recursion_error():
    assert exn.internal_to_ocaml_exception(RecursionError()) is exn.Stack_overflow


def test_foreign_error():
    original = ValueError('foreign')
    value = exn.internal_to_ocaml_exception(original)
    assert value['MEL_EXN_ID'] == exn.PY_EXN_ERROR_ID
    assert value['_1'] is original
    assert value.ocaml_fields == ('MEL_EXN_ID', '_1')
    assert exn.internal_to_ocaml_exception(exn.CamlError(value)) is value


@pytest.mark.parametrize('error', [KeyboardInterrupt(), SystemExit(3)])
def test_control_exception_propagates(error):
    with pytest.raises(type(error)) as caught:
        exn.internal_to_ocaml_exception(error)
    assert caught.value is error
    with pytest.raises(type(error)):
        try:
            raise error
        except Exception as caught:
            exn.internal_to_ocaml_exception(caught)


@pytest.mark.parametrize('operation', [caml_int32.div, caml_int32.mod])
def test_division(operation):
    with pytest.raises(exn.CamlError) as caught:
        operation(1, 0)
    assert caught.value.exn is exn.Division_by_zero


@pytest.mark.parametrize('name', [
    'Not_found', 'Division_by_zero', 'End_of_file', 'Stack_overflow',
])
def test_canonical_nullary(name):
    gc.collect()
    value = getattr(exn, name)
    assert exn._predefined_values[name] is value
    assert exn.nullary(exn.builtin_id(name)) is value
    assert exn.nullary(name) is exn.nullary(name)


def test_nullary_generative_identity():
    first = exn.create('Test.Local')
    second = exn.create('Test.Local')
    assert exn.nullary(first) is exn.nullary(first)
    assert exn.nullary(first) is not exn.nullary(second)


def test_normalized_recursion_identity():
    caught = exn.internal_to_ocaml_exception(RecursionError())
    assert caught is exn.nullary('Stack_overflow')


def test_discarded_local_nullary_values_are_reclaimed():
    gc.collect()
    baseline = len(exn._nullary_values)
    local_id = exn.create('Test.LiveLocal')
    live = exn.nullary(local_id)
    assert exn.nullary(local_id) is live
    assert isinstance(live, Block)
    assert live.ocaml_tag == 0
    assert live.ocaml_fields == ('MEL_EXN_ID',)
    assert live.ocaml_kind == 'fields'

    discarded = [exn.nullary(exn.create('Test.DiscardedLocal')) for _ in range(1500)]
    references = [weakref.ref(value) for value in discarded]
    assert len(exn._nullary_values) == baseline + 1501
    del discarded
    gc.collect()
    assert all(reference() is None for reference in references)
    assert len(exn._nullary_values) == baseline + 1
    assert exn.nullary(local_id) is live

    del live
    gc.collect()
    assert len(exn._nullary_values) == baseline


def value(name, *payload):
    return Block({'MEL_EXN_ID': name, **{
        f'_{i}': x for i, x in enumerate(payload, 1)}}, tag=0,
        fields=('MEL_EXN_ID', *(f'_{i}' for i in range(1, len(payload) + 1))))


@pytest.mark.parametrize('name, payload, expected', [
    ('Not_found', (), 'Not_found'),
    ('Division_by_zero', (), 'Division_by_zero'),
    ('End_of_file', (), 'End_of_file'),
    ('Stack_overflow', (), 'Stack overflow'),
    ('Out_of_memory', (), 'Out of memory'),
    ('Sys_blocked_io', (), 'Sys_blocked_io'),
    ('Stdlib.Exit/1', (), 'Stdlib.Exit'),
    ('Failure', ('boom',), 'Failure("boom")'),
    ('Invalid_argument', ('bad',), 'Invalid_argument("bad")'),
    ('Sys_error', ('bad',), 'Sys_error("bad")'),
    ('Match_failure', (('f', 2, 3),), 'File "f", line 2, characters 3-8: Pattern matching failed'),
    ('Assert_failure', (('f', 2, 3),), 'File "f", line 2, characters 3-9: Assertion failed'),
    ('Undefined_recursive_module', (('f', 2, 3),), 'File "f", line 2, characters 3-9: Undefined recursive module'),
    ('Test.E/123', (), 'Test.E'),
    ('Test.One/2', (7,), 'Test.One(7)'),
    ('Test.Many/1', (3, 's', True, None, 120, 1.5, (1, 2), [1]),
     'Test.Many(3, "s", 1, 0, 120, 1.5, _, _)'),
    ('Test.Float/1', (1.0, -0.0, float('inf'), float('nan')),
     'Test.Float(1., -0., inf, nan)'),
    ('Test.Slash/not_a_counter', (), 'Test.Slash/not_a_counter'),
])
def test_format_exception(name, payload, expected):
    # Expected strings verified against native OCaml 5.3.0 Printexc.to_string.
    assert exn.format_exception(value(name, *payload)) == expected


def test_ocaml_string_escaping():
    assert exn.format_exception(value('Failure', '"\\\n\udcff\x00\b\t\ré')) == (
        'Failure("\\"\\\\\\n\\255\\000\\b\\t\\r\\195\\169")')


def test_inline_record_field_order():
    record = Block({'MEL_EXN_ID': 'Test.Detail/1', 'reason': 'bad', 'number': 7},
                   tag=0, fields=('MEL_EXN_ID', 'number', 'reason'))
    assert exn.format_exception(record) == 'Test.Detail(7, "bad")'


def test_foreign_format():
    assert exn.format_exception(exn.internal_to_ocaml_exception(ValueError('bad'))) == (
        'Py.Exn.Error(ValueError: bad)')
    class Broken(Exception):
        def __str__(self):
            raise ValueError('broken printer')
    assert exn.format_exception(exn.internal_to_ocaml_exception(Broken())) == (
        'Py.Exn.Error(Broken: _)')


def test_handle_uncaught_flush_order(monkeypatch):
    events = []
    class Stream:
        def __init__(self, name):
            self.name = name
        def flush(self):
            events.append((self.name, 'flush'))
        def write(self, message):
            events.append((self.name, message))
    monkeypatch.setattr(exn.sys, 'stdout', Stream('out'))
    monkeypatch.setattr(exn.sys, 'stderr', Stream('err'))
    with pytest.raises(SystemExit) as caught:
        exn.handle_uncaught(exn.CamlError(value('Failure', 'boom')))
    assert caught.value.code == 2
    assert events[:3] == [('out', 'flush'),
                      ('err', 'Fatal error: exception Failure("boom")\n'),
                      ('err', 'flush')]
    assert events[-2:] == [('out', 'flush'), ('err', 'flush')]


def test_handle_uncaught_ascii_bytes():
    import os
    import subprocess
    import sys
    result = subprocess.run([sys.executable, '-c', '''
from melange_runtime.caml_exceptions import CamlError, handle_uncaught
print("before")
handle_uncaught(CamlError({"MEL_EXN_ID": "Assert_failure", "_1": ("é\\udcff", 1, 2)}))
'''], env=dict(os.environ, PYTHONIOENCODING='ascii:strict',
              PYTHONPATH=str(Path(__file__).resolve().parents[1])),
        capture_output=True)
    assert result.returncode == 2
    assert result.stdout == b'before\n'
    assert result.stderr == (b'Fatal error: exception File "\xc3\xa9\xff", line 1, characters 2-8: Assertion failed\n')


def test_handle_foreign_bytes_under_ascii():
    import os
    import subprocess
    import sys
    result = subprocess.run([sys.executable, '-c', """
from melange_runtime.caml_exceptions import *
print("before")
handle_uncaught(CamlError(internal_to_ocaml_exception(ValueError("é\\udcff"))))
"""], env=dict(os.environ, PYTHONIOENCODING='ascii:strict',
               PYTHONPATH=str(Path(__file__).resolve().parents[1])),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert result.returncode == 2
    assert result.stdout == (b'before\nFatal error: exception '
                             b'Py.Exn.Error(ValueError: \xc3\xa9\xff)\n')


def test_format_immediate_runtime_values():
    from melange_runtime.caml_option import NONE
    from melange_runtime.caml_polyvar import poly_tag
    assert exn.format_exception(value('Probe.E/1', poly_tag('Foo'), NONE)) == (
        'Probe.E(3505894, 0)')


@pytest.mark.parametrize('codepoint', [0xd800, 0xdc00, 0xdc7f, 0xdd00, 0xdfff])
def test_handle_foreign_lone_surrogate_under_ascii(codepoint):
    import os
    import subprocess
    import sys
    result = subprocess.run([sys.executable, '-c', f"""
from melange_runtime.caml_exceptions import *
handle_uncaught(CamlError(internal_to_ocaml_exception(ValueError(chr({codepoint})))))
"""], env=dict(os.environ, PYTHONIOENCODING='ascii:strict',
               PYTHONPATH=str(Path(__file__).resolve().parents[1])), capture_output=True)
    assert result.returncode == 2
    assert result.stdout == b''
    assert result.stderr == (
        f'Fatal error: exception Py.Exn.Error(ValueError: \\u{codepoint:04x})\n'
    ).encode('ascii')
    assert b'Traceback' not in result.stderr


@pytest.mark.parametrize("original", [ValueError("bad"), RecursionError("foreign")])
def test_explicit_foreign_boundary(original):
    wrapped = exn.foreign_error(original)
    assert isinstance(wrapped, exn.CamlError)
    assert wrapped.value["MEL_EXN_ID"] is exn.PY_EXN_ERROR_ID
    assert wrapped.value["_1"] is original
    assert exn.python_exception_name(original) == type(original).__name__
    assert exn.python_exception_message(original) == str(original)


def test_python_exception_message_fallback_and_bytes():
    class Broken(Exception):
        def __str__(self):
            raise RuntimeError("printer failed")
    assert exn.python_exception_name(Broken()) == "Broken"
    assert exn.python_exception_message(Broken()) == "_"
    assert exn.python_exception_message(ValueError("é\udcff\ud800")) == "é\udcff\\ud800"


@pytest.mark.parametrize("message, expected", [
    ("\udcc3\udca9", "é"),
    ("\udcff", "\udcff"),
    ("\ud800", "\\ud800"),
])
def test_foreign_message_is_canonical(message, expected):
    original = ValueError(message)
    assert exn.python_exception_message(original) == expected
    assert exn.format_exception(exn.foreign_error(original).value) == (
        f"Py.Exn.Error(ValueError: {expected})")


@pytest.mark.parametrize("namespace, ocaml_origin", [
    ({"__melange_compiled__": exn.COMPILED_MODULE_MARKER}, True),
    ({"__melange_compiled__": True}, False),
    ({"__name__": "melange_runtime.curry"}, False),
    ({"__name__": "melange_runtime.caml_ffi"}, False),
    ({"__name__": "foreign"}, False),
])
def test_recursion_origin(namespace, ocaml_origin):
    namespace = dict(namespace)
    exec("def recurse(): return recurse()", namespace)
    try:
        namespace["recurse"]()
    except RecursionError as original:
        error = exn.foreign_error(original)
    assert (error.value is exn.Stack_overflow) is ocaml_origin
    if not ocaml_origin:
        assert error.value["MEL_EXN_ID"] is exn.PY_EXN_ERROR_ID

def test_recursion_through_unmarked_helper():
    helper = {}
    exec("def helper(): return helper()", helper)
    namespace = {"__melange_compiled__": exn.COMPILED_MODULE_MARKER,
                 "helper": helper["helper"]}
    exec("def callback(): return helper()", namespace)
    try:
        namespace["callback"]()
    except RecursionError as original:
        error = exn.foreign_error(original)
    assert error.value is exn.Stack_overflow


def test_foreign_recursion_boundary_is_not_origin():
    foreign = {}
    exec("def recurse(): return recurse()", foreign)
    namespace = {"__melange_compiled__": exn.COMPILED_MODULE_MARKER,
                 "recurse": foreign["recurse"], "caml_ffi": caml_ffi}
    exec("def boundary():\n"
         "    return caml_ffi.call(recurse)", namespace)
    with pytest.raises(exn.CamlError) as error:
        namespace["boundary"]()
    assert error.value.value["MEL_EXN_ID"] is exn.PY_EXN_ERROR_ID


def test_reused_recursion_error_keeps_foreign_identity():
    saved = RecursionError("saved")
    def fail():
        raise saved
    for _ in range(3):
        with pytest.raises(exn.CamlError) as error:
            caml_ffi.call(fail)
        assert error.value.value["MEL_EXN_ID"] is exn.PY_EXN_ERROR_ID
        assert error.value.value["_1"] is saved


def test_local_constructor_ordinals_follow_id_lifetime():
    gc.collect()
    baseline = dict(exn._constructor_ordinals)
    live = exn.create("Test.LiveOrdinal")
    ordinal = exn.constructor_id(live)
    assert isinstance(live,str)
    assert live == str(live)
    assert hash(live) == hash(str(live))
    refs = []
    for _ in range(10000):
        value = exn.nullary(exn.create("Test.FreshOrdinal"))
        refs.append(weakref.ref(value["MEL_EXN_ID"]))
        assert exn.constructor_id(value["MEL_EXN_ID"]) > ordinal
    del value
    gc.collect()
    assert all(ref() is None for ref in refs)
    assert exn._constructor_ordinals == baseline
    assert exn.constructor_id(live) == ordinal
    later = exn.create("Test.AfterOrdinal")
    assert exn.constructor_id(later) >= ordinal + 10001
