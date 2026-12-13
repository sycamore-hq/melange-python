# SPDX-License-Identifier: MIT
import functools

import pytest

from melange_runtime import curry


def generated(arity, f):
    f._arity = arity
    return f


@pytest.mark.parametrize('n', range(1, 9))
def test_entry_points(n):
    f = generated(n, lambda *args: args)
    args = tuple(range(n))
    assert getattr(curry, f'_{n}')(f, *args) == args
    assert curry.app(f, args) == args


def test_partial_chaining_and_direct_calls():
    f = generated(4, lambda a, b, c, d: a + b + c + d)
    p = curry._1(f, 1)
    assert p._arity == 3
    p = p(2)
    assert p._arity == 2
    assert p(3, 4) == 10
    assert curry._2(p, 3, 4) == 10
    assert curry.app(f, [])._arity == 4


def test_over_application_and_partial_result():
    f = generated(1, lambda a: generated(2, lambda b, c: a + b + c))
    assert curry._3(f, 1, 2, 3) == 6
    p = curry._2(f, 1, 2)
    assert p._arity == 1
    assert p(3) == 6
    assert curry._3(curry.app(f, []), 1, 2, 3) == 6


def test_deep_over_application_is_iterative():
    def step(x):
        return step if x else 42
    step._arity = 1
    assert curry.app(step, [1] * 10000 + [0]) == 42


def test_deep_partial_application_is_flat():
    p = generated(2000, lambda *args: sum(args))
    for _ in range(1999):
        p = curry._1(p, 1)
    assert p._arity == 1
    assert p(1) == 2000


def test_signature_and_builtins():
    def f(a, b, c):
        return a + b + c
    assert curry._1(curry._1(curry._1(f, 1), 2), 3) == 6
    assert curry._1(abs, -3) == 3
    assert curry._1(len, [1, 2]) == 2
    assert curry._2(divmod, 7, 3) == (2, 1)
    assert curry._2(pow, 2, 3) == 8
    assert curry._3(pow, 2, 3, 5) == 3
    assert curry._2(functools.partial(f, 1), 2, 3) == 6


def test_objects_defaults_and_zero_arity():
    class Callable:
        def __call__(self, a, b=2, *, unused=0):
            return a + b
    assert curry._1(Callable(), 3) == 5
    assert curry._2(Callable(), 3, 4) == 7
    assert curry.app(lambda: 42, []) == 42
    assert curry._1(lambda: abs, -4) == 4
    assert curry.app(generated(0, lambda: 7), []) == 7
    assert curry._1(generated(0, lambda: abs), -4) == 4


@pytest.mark.parametrize('arity', [None, True, -1, 1.5, '2'])
def test_invalid_metadata(arity):
    f = generated(arity, lambda x: x)
    with pytest.raises(TypeError, match='_arity'):
        curry._1(f, 1)


def test_metadata_takes_precedence():
    f = generated(2, lambda *args: args)
    assert curry._1(f, 1)._arity == 1
    assert curry._2(f, 1, 2) == (1, 2)


def test_errors():
    with pytest.raises(TypeError, match='callable'):
        curry._1(3, 1)
    with pytest.raises(TypeError, match='callable'):
        curry._2(abs, 1, 2)
    with pytest.raises(TypeError, match='cannot determine'):
        curry._1(dict, 1)
    with pytest.raises(TypeError, match='unsupported'):
        curry._1(lambda *args: args, 1)
    with pytest.raises(TypeError, match='unsupported'):
        curry._1(lambda a, *, b: a + b, 1)
    def raises(x):
        raise ValueError('body error')
    with pytest.raises(ValueError, match='body error'):
        curry._1(raises, 1)
