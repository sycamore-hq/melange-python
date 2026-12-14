# SPDX-License-Identifier: MIT
import gc
import weakref
import pytest
from melange_runtime import caml_exceptions as exn
from melange_runtime.caml_block import Block
from melange_runtime.caml_option import NONE


def test_slot_identity_and_lifetime():
    first, second = exn.create("Local.E"), exn.create("Local.E")
    value = exn.nullary(first)
    assert exn.caml_exn_slot_name(value) == "Local.E"
    assert exn.caml_exn_slot_id(value) == exn.constructor_id(first)
    assert exn.constructor_id(first) < exn.constructor_id(second)
    assert exn.caml_exn_slot_id(exn.Not_found) == -7
    ref = weakref.ref(first)
    del first, value
    gc.collect()
    assert ref() is None


def test_payload_fields():
    value = Block({"MEL_EXN_ID": exn.create("E"), "_1": 42,
                   "_2": 'a\n"', "_3": 1.0, "_4": (1, 2)},
                  tag=0, fields=("MEL_EXN_ID", "_1", "_2", "_3", "_4"))
    assert exn.caml_exn_fields(value) == '(42, "a\\n\\"", 1., _)'
    assert exn.caml_exn_fields(exn.Not_found) == ""


def test_reduced_backtrace_contract():
    exn.caml_record_backtrace(True)
    assert exn.caml_backtrace_status()
    token = exn.caml_get_exception_raw_backtrace()
    assert token == ()
    assert exn.caml_restore_raw_backtrace(exn.Not_found, token) is None
    assert exn.caml_convert_raw_backtrace(token) == []
    assert exn.caml_get_current_callstack(10) == ()
    assert exn.caml_raw_backtrace_next_slot(0) is NONE
    assert exn.caml_ml_debug_info_status() == 0
    with pytest.raises(exn.CamlError):
        exn.caml_raw_backtrace_slot(token, 0)
    exn.caml_register_named_value("test", exn.Not_found)
    assert exn._named_values.pop("test") is exn.Not_found
    exn.caml_record_backtrace(False)


def test_uncaught_printer_hook_and_fallback(monkeypatch):
    monkeypatch.setitem(exn._named_values, "Printexc.to_string", lambda _: "custom")
    assert exn._uncaught_message(exn.Not_found) == "custom"

    def broken(_):
        raise exn.CamlError(exn.Not_found)

    monkeypatch.setitem(exn._named_values, "Printexc.to_string", broken)
    assert exn._uncaught_message(exn.Not_found) == "Not_found"


@pytest.mark.parametrize("status", [None, 0, 7])
def test_shutdown_hook_flushes_before_hard_exit(monkeypatch, status):
    import os
    from melange_runtime import caml_sys
    events = []
    monkeypatch.setattr(exn, "_shutdown_finished", False)
    monkeypatch.setattr(caml_sys, "flush_exit_streams", lambda: events.append("flush"))
    monkeypatch.setattr(os, "_exit", lambda code: events.append(("exit", code)))
    def callback(_unit):
        events.append("callback")
        if status is not None:
            raise SystemExit(status)
    exn._run_at_exit(callback)
    assert events == (["callback", "flush"] if status is None else
                      ["callback", "flush", ("exit", status)])


def test_reentrant_exit_uses_bounded_frames_then_heap_snapshots(monkeypatch):
    import inspect
    from melange_runtime import caml_sys
    events, depths = [], []
    callbacks = {"contents": 0}
    def register(callback):
        callbacks["contents"] = {"hd": {"contents": callback},
                                 "tl": callbacks["contents"]}
    def drain(_):
        caml_sys.do_at_exit(callbacks, lambda _: None)
    register(lambda _: events.append("older"))
    def exit_callback(_):
        frame, depth = inspect.currentframe(), 0
        while frame is not None:
            depth += 1
            frame = frame.f_back
        depths.append(depth)
        try:
            caml_sys.exit_with_callbacks(drain, 7)
        except Exception:
            events.append("incorrectly caught")
    for _ in range(2500):
        register(exit_callback)
    monkeypatch.setattr(caml_sys, "_exit_drain_active", False)
    monkeypatch.setattr(caml_sys, "_exit_drain_depth", 0)
    def terminate(code):
        raise SystemExit(code)
    monkeypatch.setattr(caml_sys, "caml_sys_exit", terminate)
    with pytest.raises(SystemExit) as caught:
        caml_sys.do_at_exit(callbacks, lambda _: None)
    assert caught.value.code == 7
    assert events == ["older"]
    assert len(depths) == 2500
    assert max(depths) - min(depths) <= 16 * caml_sys._MAX_DIRECT_REENTRANT_EXIT
    assert len(set(depths[caml_sys._MAX_DIRECT_REENTRANT_EXIT:])) == 1
    assert caml_sys._exit_drain_depth == 0
    assert not caml_sys._exit_drain_active


@pytest.mark.parametrize("ocaml", [False, True])
def test_excepthook_uses_shared_retry_before_reporting(monkeypatch, capsys, ocaml):
    import os
    from melange_runtime import caml_sys
    events = []
    error = exn.CamlError(exn.Not_found) if ocaml else ValueError("original")
    monkeypatch.setattr(exn, "_shutdown_finished", False)
    monkeypatch.setitem(exn._named_values, "Pervasives.do_at_exit",
                        lambda _: events.append("drained"))
    monkeypatch.setattr(caml_sys, "flush_exit_streams", lambda: events.append("flushed"))
    monkeypatch.setattr(os, "_exit", lambda code: events.append(("exit", code)))
    exn._shutdown_excepthook(type(error), error, None)
    assert events[0] == "drained"
    assert events[-1] == ("exit", 2 if ocaml else 1)
    text = capsys.readouterr().err
    assert ("Fatal error: exception Not_found" if ocaml else "ValueError: original") in text


def test_excepthook_delegates_without_ocaml_shutdown(monkeypatch):
    calls = []
    monkeypatch.delitem(exn._named_values, "Pervasives.do_at_exit", raising=False)
    monkeypatch.setattr(exn, "_prior_excepthook", lambda *args: calls.append(args))
    error = ValueError("original")
    exn._shutdown_excepthook(ValueError, error, None)
    assert calls == [(ValueError, error, None)]


def test_raw_excepthook_preserves_prior_reporter_after_retry(monkeypatch):
    import os
    from melange_runtime import caml_sys
    events = []
    original = ValueError("original")
    monkeypatch.setattr(exn, "_shutdown_finished", False)
    monkeypatch.setitem(exn._named_values, "Pervasives.do_at_exit",
                        lambda _: events.append("retry"))
    monkeypatch.setattr(exn, "_prior_excepthook",
                        lambda kind, error, tb: events.append(("reported", error)))
    monkeypatch.setattr(caml_sys, "flush_exit_streams", lambda: events.append("flush"))
    monkeypatch.setattr(os, "_exit", lambda code: events.append(("exit", code)))
    exn._shutdown_excepthook(ValueError, original, None)
    assert events == ["retry", ("reported", original), "flush", ("exit", 1)]


def test_fatal_printer_exit_uses_same_status_path(monkeypatch, capsys):
    from melange_runtime import caml_sys
    monkeypatch.setattr(exn, "_shutdown_finished", False)
    monkeypatch.setitem(exn._named_values, "Pervasives.do_at_exit", lambda _: None)
    def printer(_):
        raise SystemExit(9)
    monkeypatch.setitem(exn._named_values, "Printexc.to_string", printer)
    monkeypatch.setattr(caml_sys, "flush_exit_streams", lambda: None)
    assert exn._fatal_shutdown(exn.CamlError(exn.Not_found)) == 9
    assert capsys.readouterr().err == ""
