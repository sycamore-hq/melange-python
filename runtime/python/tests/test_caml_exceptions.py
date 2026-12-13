# SPDX-License-Identifier: MIT
import pytest

from melange_runtime import caml_exceptions as exn, caml_int32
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
    assert exn.create('Test.Unique') == 'Test.Unique/1'
    assert exn.create('Test.Unique') == 'Test.Unique/2'
    assert exn.create('Test.Other') == 'Test.Other/1'


def test_recursion_error():
    assert exn.internal_to_ocaml_exception(RecursionError()) is exn.Stack_overflow


def test_foreign_error():
    original = ValueError('foreign')
    value = exn.internal_to_ocaml_exception(original)
    assert value['MEL_EXN_ID'] == exn.FOREIGN_EXN_ID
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
    value = getattr(exn, name)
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
