# SPDX-License-Identifier: MIT
import os
import signal
import sys

import pytest
from melange_runtime import caml_sys as s, caml_option
from melange_runtime.caml_exceptions import CamlError


def test_environment(monkeypatch):
    monkeypatch.setenv("MELANGE_SYS_TEST", "é\udcff")
    assert s.caml_sys_getenv("MELANGE_SYS_TEST") == "é\udcff"
    assert caml_option.val_from_option(s.caml_sys_getenv_opt("MELANGE_SYS_TEST")) == "é\udcff"
    monkeypatch.delenv("MELANGE_SYS_TEST")
    assert s.caml_sys_getenv_opt("MELANGE_SYS_TEST") is caml_option.NONE
    with pytest.raises(CamlError) as caught:
        s.caml_sys_getenv("MELANGE_SYS_TEST")
    assert caught.value.value["MEL_EXN_ID"] == "Not_found"


def test_process(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["program", "é", "\udcff"])
    assert s.caml_sys_argv() == ["program", "é", "\udcff"]
    assert s.caml_sys_executable_name() == "program"
    assert isinstance(s.caml_sys_time(), float)
    assert 0 <= s.caml_sys_time() <= s.caml_sys_time()
    assert s.caml_sys_os_type() == ("Win32" if os.name == "nt" else "Unix")
    seeds = s.caml_sys_random_seed()
    assert len(seeds) >= 2 and all(type(n) is int and -(2**31) <= n < 2**31 for n in seeds)
    assert s.caml_runtime_variant() == s.caml_runtime_parameters() == ""
    for value in (True, False, True, False):
        s.caml_ml_enable_runtime_warnings(value)
        assert s.caml_ml_runtime_warnings_enabled() is value


def test_filesystem(tmp_path):
    old = s.caml_sys_getcwd()
    directory = str(tmp_path / "sub")
    s.caml_sys_mkdir(directory, 0o700)
    try:
        s.caml_sys_chdir(directory)
        assert s.caml_sys_getcwd() == directory
        flags = {"hd": 1, "tl": {"hd": 3, "tl": {"hd": 4, "tl": 0}}}
        fd = s.caml_sys_open("é\udcff", flags, 0o600)
        os.write(fd, b"hello")
        os.close(fd)
        assert s.caml_sys_file_exists("é\udcff")
        assert s.caml_sys_is_regular_file("é\udcff")
        assert not s.caml_sys_is_directory("é\udcff")
        assert s.caml_sys_is_directory(".")
        assert not s.caml_sys_is_regular_file(".")
        assert s.caml_sys_read_directory(".") == ["é\udcff"]
        s.caml_sys_rename("é\udcff", "renamed")
        s.caml_sys_remove("renamed")
        assert not s.caml_sys_file_exists("renamed")
        for fn, args in [(s.caml_sys_open, ("absent", 0, 0)),
                         (s.caml_sys_remove, ("absent",)),
                         (s.caml_sys_is_directory, ("absent",)),
                         (s.caml_sys_is_regular_file, ("absent",)),
                         (s.caml_sys_read_directory, ("absent",)),
                         (s.caml_sys_rename, ("absent", "new")),
                         (s.caml_sys_chdir, ("absent",)),
                         (s.caml_sys_rmdir, ("absent",))]:
            with pytest.raises(CamlError) as caught:
                fn(*args)
            assert caught.value.value["MEL_EXN_ID"] == "Sys_error"
        assert s.caml_sys_system_command("exit 7") == 7
    finally:
        s.caml_sys_chdir(old)
        s.caml_sys_rmdir(directory)


def test_signals():
    assert s.caml_sys_convert_signal_number(-6) == signal.SIGINT
    assert s.caml_sys_rev_convert_signal_number(signal.SIGINT) == -6
    assert s.caml_sys_convert_signal_number(500) == 500
    assert s.caml_sys_rev_convert_signal_number(500) == 500
    if hasattr(signal, "SIGUSR1"):
        old = s.caml_install_signal_handler(-12, 1)
        try:
            assert s.caml_install_signal_handler(-12, 0) == 1
            action = {"TAG": 0, "_0": lambda number: None}
            assert s.caml_install_signal_handler(-12, action) == 0
            assert s.caml_install_signal_handler(-12, 1) is action
        finally:
            s.caml_install_signal_handler(-12, old)


def test_argv_identity_and_mutation(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["program", "one"])
    argv = s.caml_sys_argv()
    assert s.caml_sys_argv() is argv
    argv[0] = "changed"
    sys.argv.append("host mutation")
    assert s.caml_sys_argv() is argv
    assert s.caml_sys_argv() == ["changed", "one"]
    monkeypatch.setattr(sys, "argv", ["replacement"])
    assert s.caml_sys_argv() == ["replacement"]
    assert s.caml_sys_argv() is not argv


@pytest.mark.parametrize("portable,name", [(-29, "SIGIO"), (-30, "SIGWINCH")])
def test_additional_signals(portable, name):
    if not hasattr(signal, name):
        pytest.skip("signal unavailable")
    native = getattr(signal, name)
    assert s.caml_sys_convert_signal_number(portable) == native
    assert s.caml_sys_rev_convert_signal_number(native) == portable
    old = s.caml_install_signal_handler(portable, 1)
    try:
        assert signal.getsignal(native) == signal.SIG_IGN
        assert s.caml_install_signal_handler(portable, 0) == 1
    finally:
        s.caml_install_signal_handler(portable, old)


def test_command_signaled_shell():
    assert s.caml_sys_system_command("kill -TERM $$") == 255
