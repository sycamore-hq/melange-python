from melange_runtime.caml_io import flush, print_endline, print_string


def test_print_endline(capsys):
    print_endline("hello")
    out, err = capsys.readouterr()
    assert out == "hello\n"
    assert err == ""


def test_print_string_and_flush(capsys):
    print_string("hello")
    flush()
    out, err = capsys.readouterr()
    assert out == "hello"
    assert err == ""
