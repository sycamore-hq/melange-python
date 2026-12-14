# SPDX-License-Identifier: MIT
"""Private OCaml Random seed hashing (not a cryptographic random generator)."""
import hashlib
from . import caml_string


def caml_random_seed_digest(data):
    """Return the 16 MD5 bytes as a byte-preserving OCaml string."""
    raw = caml_string.encode(data) if isinstance(data, str) else bytes(data)
    return caml_string.decode(hashlib.md5(raw).digest())
