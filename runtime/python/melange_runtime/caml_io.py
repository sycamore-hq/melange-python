"""Stdlib-facing I/O for generated Python."""

# SPDX-License-Identifier: MIT

import sys


def print_string(text: str) -> None:
    stream = sys.stdout
    if hasattr(stream, "buffer"):
        stream.flush()
        stream.buffer.write(text.encode("utf-8", "surrogateescape"))
    else:
        stream.write(text)


def print_endline(text: str) -> None:
    print_string(text)
    print_string("\n")
    flush()


def flush() -> None:
    sys.stdout.flush()
