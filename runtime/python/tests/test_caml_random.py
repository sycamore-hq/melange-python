# SPDX-License-Identifier: MIT
import hashlib
import pytest
from melange_runtime import caml_random, caml_string


@pytest.mark.parametrize('raw', [b'', b'a', b'abc', bytes(range(256)), b'\x00\xff\xc3\xa9'])
@pytest.mark.parametrize('kind', ['bytes', 'bytearray', 'string', 'list'])
def test_digest(raw, kind):
    value = {'bytes': raw, 'bytearray': bytearray(raw),
             'string': caml_string.decode(raw), 'list': list(raw)}[kind]
    result = caml_random.caml_random_seed_digest(value)
    assert isinstance(result, str)
    assert caml_string.length(result) == 16
    assert caml_string.encode(result) == hashlib.md5(raw).digest()
