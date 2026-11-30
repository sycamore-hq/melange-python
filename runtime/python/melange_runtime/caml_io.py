"""Stdlib-facing I/O for generated Python."""

# SPDX-License-Identifier: MIT

import sys


def print_string(text: str) -> None:
    sys.stdout.write(text)


def print_endline(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.write("\n")
    flush()


def flush() -> None:
    sys.stdout.flush()
