# SPDX-License-Identifier: MIT
import json
import os
import subprocess
import sys
from pathlib import Path
import pytest
from melange_runtime.caml_hash import caml_hash, caml_string_hash
from melange_runtime.caml_compare import caml_equal
from melange_runtime.caml_block import Block, variant
from melange_runtime.caml_option import NONE, some
from melange_runtime.caml_polyvar import poly_block


@pytest.mark.parametrize("a,b", [(0.0,-0.0), ("é", "é"),
    (bytearray(b"abc"), bytearray(b"abc")), ((1,2),(1,2)),
    ([1,2],[1,2]), (some(NONE),some(NONE)),
    (poly_block("Foo", 1),poly_block("Foo",1)),
    (variant(1,("x",),(2,)),variant(1,("x",),(2,)))])
def test_equal_hashes(a,b):
    assert caml_equal(a,b)
    for seed in [0, 1, -1, 42]:
        assert caml_hash(10,100,seed,a) == caml_hash(10,100,seed,b)
        assert 0 <= caml_hash(10,100,seed,a) <= 0x3fffffff


def test_bounds_and_cycles():
    a = Block({}, tag=0, fields=("next",))
    a["next"] = a
    assert isinstance(caml_hash(10,100,0,a), int)
    assert caml_hash(0,100,42,"x") == caml_hash(0,100,42,"y")
    assert caml_hash(1,100,0,(1,2)) == caml_hash(1,100,0,(1,3))
    assert caml_hash(10,1,0,(1,2)) == caml_hash(10,1,0,(3,4))
    assert caml_hash(10,-1,0,a) == caml_hash(10,256,0,a)
    assert caml_hash(10,999,0,a) == caml_hash(10,256,0,a)
    assert caml_hash(10,100,0,float("nan")) == caml_hash(10,100,0,-float("nan"))
    assert isinstance(caml_hash(10,100,0,lambda x:x), int)


def test_native_vectors():
    # OCaml 5.3 Hashtbl.seeded_hash / seeded_hash_param vectors.
    assert caml_string_hash(0, "hello") == 840920576
    assert caml_hash(10,100,0,0) == 129913994
    assert caml_hash(10,100,0,1) == 883721435
    assert caml_hash(10,100,0,-1) == 911466517
    assert caml_hash(10,100,0,(1,"abc")) == 136873487
    assert caml_hash(10,100,0,0.0) == 256347020
    assert caml_hash(10,100,0,float("nan")) == 841516429
    from melange_runtime.caml_exceptions import Failure
    assert caml_hash(10,100,0,Failure) == 142070460
    assert caml_string_hash(42,"hello") == 65176872


def test_randomized_python_hash_seed():
    code = """
import json
from melange_runtime.caml_hash import caml_hash, caml_string_hash
from melange_runtime.caml_block import Block, variant
from melange_runtime.caml_polyvar import poly_block
from melange_runtime.caml_option import NONE, some
values = ["é\\udcff", bytearray(b"abc"), Block({"z":1,"a":2},tag=0,fields=("z","a")),
          variant(1,("_0",),("x",)), [1,2], (1,"x"), -0.0, float("nan"),
          poly_block("Foo",42), some(NONE)]
print(json.dumps([caml_hash(10,100,42,v) for v in values] + [caml_string_hash(42,"abc")]))
"""
    results = [subprocess.check_output([sys.executable, "-c", code],
        env=dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=str(Path(__file__).resolve().parents[1])), text=True) for seed in ["1", "42"]]
    assert results[0] == results[1]
    assert len(json.loads(results[0])) == 11


def test_exception_and_record_descriptors():
    a = Block({"a":2,"z":1}, tag=0, fields=("z","a"))
    b = Block({"z":1,"a":2}, tag=0, fields=("z","a"))
    assert caml_equal(a,b)
    assert caml_hash(10,100,42,a) == caml_hash(10,100,42,b)
    a = Block({"MEL_EXN_ID":"Failure", "_1":"x"}, tag=0, fields=("MEL_EXN_ID","_1"))
    b = Block(dict(a), tag=0, fields=a.ocaml_fields)
    assert caml_hash(10,100,42,a) == caml_hash(10,100,42,b)


def test_wide_block_hash_only_reads_enqueued_children():
    class CountingBlock(Block):
        reads = 0

        def __getitem__(self, key):
            self.reads += 1
            return super().__getitem__(key)

    names = tuple(str(i) for i in range(10000))
    value = CountingBlock(dict.fromkeys(names, 0), tag=0, fields=names)
    caml_hash(1,1,0,value)
    assert value.reads == 0
    caml_hash(1,3,0,value)
    assert value.reads == 2


def test_caml_error_hashes_its_ocaml_payload():
    from melange_runtime.caml_exceptions import CamlError, Failure
    payloads = [Failure, Block({"MEL_EXN_ID":"Failure", "_1":"x"},
                              tag=0, fields=("MEL_EXN_ID","_1"))]
    for value in payloads:
        assert caml_hash(10,100,0,CamlError(value)) == caml_hash(10,100,0,value)
