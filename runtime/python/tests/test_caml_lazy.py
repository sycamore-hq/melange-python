# SPDX-License-Identifier: MIT
import pytest
from melange_runtime import caml_lazy as lazy, caml_exceptions as exn


def test_cache_value_and_is_val():
    calls = []
    cell = {"LAZY_DONE": False, "VAL": lambda: calls.append(1) or 42}
    assert not lazy.caml_lazy_is_val(cell)
    assert lazy.caml_lazy_force(cell) == 42
    assert lazy.caml_lazy_force_val(cell) == 42
    assert lazy.caml_lazy_is_val(cell)
    assert calls == [1]
    for value in (None, 0, 1.5, lambda: 1):
        assert lazy.caml_lazy_is_val(value)
        assert lazy.caml_lazy_force(value) is value


def test_cached_exception_identity():
    error = exn.CamlError(exn.Not_found)
    calls = []
    def fail():
        calls.append(1)
        raise error
    cell = {"LAZY_DONE": False, "VAL": fail}
    for _ in range(2):
        with pytest.raises(exn.CamlError) as caught:
            lazy.caml_lazy_force(cell)
        assert caught.value is not error
        assert caught.value.value is exn.Not_found
        assert not lazy.caml_lazy_is_val(cell)
    assert calls == [1]


def test_recursive_force_is_undefined_and_cached():
    cell = {"LAZY_DONE": False}
    cell["VAL"] = lambda: lazy.caml_lazy_force(cell)
    errors = []
    for _ in range(2):
        with pytest.raises(exn.CamlError) as caught:
            lazy.caml_lazy_force(cell)
        errors.append(caught.value)
    assert errors[0] is not errors[1]
    assert errors[0].value is errors[1].value
    assert exn.caml_exn_slot_name(errors[0].value) == "CamlinternalLazy.Undefined"
    assert not cell["_forcing"]

@pytest.mark.parametrize("foreign", [False, True])
def test_failure_retries_do_not_retain_thunk_or_grow_tracebacks(foreign):
    import gc
    import weakref

    error = ValueError("foreign") if foreign else None
    def thunk():
        if foreign:
            raise error
        raise exn.CamlError(exn.Not_found)
    ref = weakref.ref(thunk)
    cell = {"LAZY_DONE": False, "VAL": thunk}
    del thunk
    depths = {}
    payloads = []
    for i in range(10001):
        try:
            lazy.caml_lazy_force(cell)
        except BaseException as caught:
            if foreign:
                assert caught is error
            else:
                assert caught.value is exn.Not_found
                payloads.append(caught.value)
            if i in (0, 10, 10000):
                depth, tb = 0, caught.__traceback__
                while tb is not None:
                    depth += 1
                    tb = tb.tb_next
                depths[i] = depth
    gc.collect()
    assert ref() is None
    assert depths[10] == depths[10000]
    assert depths[10000] <= 4
    assert "VAL" in cell and cell["VAL"] is not ref()


@pytest.mark.parametrize("graph", ["context", "cause", "group", "cycle"])
def test_retained_exception_graph_releases_thunk_and_capture(graph):
    import gc
    import weakref

    class Resource:
        pass

    if graph == "group":
        error = BaseExceptionGroup("outer", [
            KeyError("leaf"),
            BaseExceptionGroup("nested", [KeyboardInterrupt("control")]),
        ])
    else:
        error = ValueError("cached")

    def make_cell():
        resource = Resource()

        def thunk(_unit):
            # This local would keep the capture alive through any retained frame.
            capture = resource
            assert capture is resource
            try:
                if graph == "group":
                    raise error.exceptions[0]
                raise KeyError("context")
            except BaseException as context:
                if graph == "cycle":
                    context.__cause__ = error
                if graph == "cause":
                    raise error from context
                raise error

        return (lazy.from_fun(thunk), weakref.ref(thunk), weakref.ref(resource))

    value, thunk_ref, capture_ref = make_cell()
    depths = []
    for i in range(10001):
        try:
            lazy.caml_lazy_force(value)
        except BaseException as caught:
            assert caught is error
            if i in (10, 10000):
                depth, tb = 0, caught.__traceback__
                while tb is not None:
                    depth += 1
                    tb = tb.tb_next
                depths.append(depth)
    gc.collect()
    assert thunk_ref() is None
    assert capture_ref() is None
    assert depths[0] == depths[1] <= 4

    pending, seen = [error], set()
    while pending:
        node = pending.pop()
        if id(node) in seen:
            continue
        seen.add(id(node))
        if node is not error:
            assert node.__traceback__ is None
        pending.extend(child for child in (node.__context__, node.__cause__)
                       if child is not None)
        if isinstance(node, BaseExceptionGroup):
            pending.extend(node.exceptions)


def test_from_fun_preserves_original_unit_thunk():
    from melange_runtime import caml_compare as compare
    calls = []
    def thunk(unit):
        assert unit is None
        calls.append(1)
        return 42
    x, y = lazy.from_fun(thunk), lazy.from_fun(thunk)
    assert x is not y
    assert x["VAL"] is y["VAL"] is thunk
    assert compare.caml_compare(x, y) == 0
    with pytest.raises(exn.CamlError):
        compare.caml_equal(x, y)
    assert lazy.caml_lazy_force(x) == 42
    assert not lazy.caml_lazy_is_val(y)
    assert calls == [1]


@pytest.mark.parametrize("kind", ["system_exit", "reentrant_exit"])
def test_process_control_is_not_cached(kind):
    from melange_runtime import caml_sys
    control = (SystemExit(7) if kind == "system_exit" else caml_sys._ReentrantExit(7))
    calls = []
    def thunk():
        calls.append(1)
        raise control
    value = {"LAZY_DONE": False, "VAL": thunk}
    for _ in range(2):
        with pytest.raises(type(control)) as caught:
            lazy.caml_lazy_force(value)
        assert caught.value is control
        assert value["VAL"] is thunk
        assert not value["_forcing"]
        assert not lazy.caml_lazy_is_val(value)
        assert "_foreign_exception" not in value
        assert "_exception_value" not in value
    assert calls == [1, 1]


def test_deep_reentrant_exit_cannot_enter_lazy_cache(monkeypatch):
    from melange_runtime import caml_sys
    monkeypatch.setattr(caml_sys, "_exit_drain_depth", caml_sys._MAX_DIRECT_REENTRANT_EXIT)
    monkeypatch.setattr(caml_sys, "_exit_drain_active", True)
    def thunk(_):
        caml_sys.exit_with_callbacks(lambda _: None, 7)
    value = lazy.from_fun(thunk)
    with pytest.raises(caml_sys._ReentrantExit):
        lazy.caml_lazy_force(value)
    assert value["VAL"] is thunk
    assert not value["_forcing"]
    assert "_foreign_exception" not in value
    assert "_exception_value" not in value
