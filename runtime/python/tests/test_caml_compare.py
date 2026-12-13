# SPDX-License-Identifier: MIT
import math
import pytest
from melange_runtime import caml_compare as c
from melange_runtime.caml_block import Block, variant
from melange_runtime.caml_option import NONE, some
from melange_runtime.caml_polyvar import poly_tag, poly_block
from melange_runtime.caml_ref import make
from melange_runtime.caml_exceptions import CamlError
from melange_runtime import curry


def record(z, a):
    return Block({"a": a, "z": z}, tag=0, fields=("z", "a"))


def cons(hd, tl):
    return Block({"hd": hd, "tl": tl}, tag=0, fields=("hd", "tl"))


@pytest.mark.parametrize("wrap", [lambda x:x, lambda x:(x,), lambda x:[x],
    lambda x:record(x, 1), lambda x:variant(0, ("_0",), (x,)),
    lambda x:cons(x, 0), some, make, lambda x:poly_block("Foo", x)])
def test_nan_at_every_depth(wrap):
    a, b = wrap(float("nan")), wrap(1.0)
    assert c.caml_compare(a, a) == 0
    assert c.caml_compare(a, b) == -1
    assert c.caml_compare(b, a) == 1
    assert not c.caml_equal(a, a)
    assert c.caml_notequal(a, a)
    for op in [c.caml_lessthan, c.caml_lessequal, c.caml_greaterthan, c.caml_greaterequal]:
        assert not op(a, a)
        assert not op(a, b)
        assert not op(b, a)
    for op in [c.caml_min, c.caml_max]:
        assert op(a, b) is b
        assert op(b, a) is a


@pytest.mark.parametrize("fn", [lambda x:x, curry.app(lambda x,y:x, (1,)), len])
def test_functions(fn):
    assert c.caml_compare(fn, fn) == 0
    for op in [c.caml_equal, c.caml_notequal, c.caml_lessthan, c.caml_lessequal,
               c.caml_greaterthan, c.caml_greaterequal, c.caml_min, c.caml_max]:
        for a,b in [(fn,fn), ((fn,), (fn,))]:
            with pytest.raises(CamlError) as error:
                op(a,b)
            assert error.value.value["MEL_EXN_ID"] == "Invalid_argument"
            assert error.value.value["_1"] == "compare: functional value"
    with pytest.raises(CamlError):
        c.caml_compare(fn, lambda x:x)


def test_structures():
    assert c.caml_compare(record(1, 9), record(2, 0)) < 0
    assert c.caml_compare(variant(0, ("_0",), (9,)), variant(1, ("_0",), (0,))) < 0
    assert c.caml_compare(0, variant(0, ("_0",), (0,))) < 0
    assert c.caml_compare(poly_tag("Foo"), poly_tag("Bar")) > 0
    assert c.caml_compare(poly_block("Foo", 1), poly_block("Foo", 2)) < 0
    assert c.caml_compare(NONE, some(None)) < 0
    assert c.caml_compare(NONE, some(NONE)) < 0
    assert c.caml_compare(some(NONE), some(some(NONE))) < 0
    assert c.caml_equal(some(NONE), some(NONE))
    assert c.caml_compare(make(1), make(2)) < 0
    assert c.caml_compare([1, 9], [2]) > 0  # block size precedes fields
    assert c.caml_compare("\udcff", "é") > 0  # byte ordering, not code points
    assert c.caml_equal(bytearray(b"abc"), bytearray(b"abc"))
    assert c.caml_compare(False, True) < 0
    assert c.caml_equal(-0.0, 0.0)
    assert c.caml_compare(-7, 5) < 0
    a, b = (1,2), (1,2)
    assert c.caml_min(a,b) is a
    assert c.caml_max(a,b) is a


def test_long_lists():
    a = b = 0
    for i in range(10000):
        a, b = cons(i, a), cons(i, b)
    assert c.caml_equal(a,b)
    assert c.caml_compare(a,b) == 0
    b["hd"] = -1
    assert c.caml_compare(a,b) > 0

def test_absence_precedes_unreached_function():
    f = lambda x:x
    assert c.caml_compare(NONE, some(f)) < 0
    assert c.caml_min(NONE, some(f)) is NONE
    assert c.caml_compare(some(NONE), some(some(f))) < 0


def test_exception_payloads_and_unreached_fields():
    a = Block({"MEL_EXN_ID":"Failure", "_1":"a"}, tag=0, fields=("MEL_EXN_ID","_1"))
    b = Block({"MEL_EXN_ID":"Failure", "_1":"b"}, tag=0, fields=("MEL_EXN_ID","_1"))
    assert c.caml_compare(a,b) < 0
    assert c.caml_equal(a,a)
    f = lambda x:x
    assert c.caml_compare((0,f),(1,f)) < 0
    assert not c.caml_equal((0,f),(1,f))


def test_representation_categories_and_opaque_exceptions():
    from types import SimpleNamespace
    assert not c.caml_equal(True, 1)
    assert not c.caml_equal(False, 0)
    assert not c.caml_equal(0, 0.0)
    assert not c.caml_equal("abc", bytearray(b"abc"))
    assert not c.caml_equal(poly_tag("Foo"), "Foo")
    assert c.caml_equal(SimpleNamespace(z=1, a=2), (1,2))
    assert c.caml_equal(SimpleNamespace(_private=1, a=2), (1,2))
    a, b = ValueError("x"), ValueError("x")
    assert c.caml_equal(a,a)
    assert not c.caml_equal(a,b)
    assert c.caml_compare(a,b) == -c.caml_compare(b,a)


def test_constructor_allocation_order():
    from melange_runtime.caml_exceptions import create, constructor_id, nullary
    first, second = create("Z_test"), create("A_test")
    assert constructor_id(first) < constructor_id(second)
    assert c.caml_compare(nullary(first), nullary(second)) < 0
    assert c.caml_compare(nullary("Not_found"), nullary("Failure")) < 0
    assert c.caml_compare(nullary("Not_found"),
        Block({"MEL_EXN_ID":"Failure","_1":"x"},tag=0,fields=("MEL_EXN_ID","_1"))) > 0
    ids = [create("Repeated") for _ in range(12)]
    assert c.caml_compare(nullary(ids[8]), nullary(ids[10])) < 0


@pytest.mark.parametrize("op", [c.caml_equal, c.caml_notequal, c.caml_compare,
                               c.caml_lessthan, c.caml_lessequal])
def test_foreign_exception_lifetime(op):
    import gc
    import weakref

    class E(Exception):
        __hash__ = None

    a, b = E(), E()
    ref = weakref.ref(a)
    op(a, b)
    del a, b
    gc.collect()
    assert ref() is None


def test_nonweakrefable_exception_order_does_not_register():
    before = len(c._foreign_ordinals)
    a, b = ValueError(), ValueError()
    assert c.caml_compare(a,b) == -c.caml_compare(b,a)
    assert len(c._foreign_ordinals) == before


def test_wide_blocks_read_fields_lazily():
    class CountingBlock(Block):
        reads = 0

        def __getitem__(self, key):
            self.reads += 1
            return super().__getitem__(key)

    names = tuple(str(i) for i in range(10000))
    a = CountingBlock(dict.fromkeys(names, 0), tag=0, fields=names)
    b = CountingBlock(dict.fromkeys(names, 1), tag=0, fields=names)
    assert c.caml_compare(a,b) < 0
    assert a.reads == b.reads == 1
    a.reads = 0
    shorter = Block({}, tag=0, fields=())
    assert c.caml_compare(a,shorter) > 0
    assert a.reads == 0


def test_caml_error_unwraps_for_comparison():
    from melange_runtime.caml_exceptions import CamlError, Failure
    wrapped = CamlError(Failure)
    assert c.caml_equal(wrapped, Failure)
    assert c.caml_compare(wrapped, Failure) == 0


def test_module_coercion_checks_runtime_layout_not_public_exports():
    from types import ModuleType, SimpleNamespace
    from melange_runtime import caml_module
    from melange_runtime.caml_hash import caml_hash

    module = ModuleType("Layout")
    module.Alias = SimpleNamespace(f=lambda x:x)
    module.i = 1
    module.__melange_export_names = {"Alias":"Alias", "i":"i"}
    module.__all__ = ["Alias", "i"]
    module._mel_runtime_fields = ("i",)
    source = SimpleNamespace(M=module)

    def restored(_module):
        return (module.__melange_export_names, module.__all__,
                {"Alias":"Alias", "i":"i"}, {}, {})

    caml_module.complete_unit(vars(source), {}, {"M":restored})
    assert source.M is not module
    assert source.M._mel_runtime_fields == ("Alias","i")
    with pytest.raises(CamlError):
        c.caml_equal(source.M, source.M)

    module._mel_runtime_fields = ("Alias","i")
    source = SimpleNamespace(M=module)

    def erased(_module):
        return (module.__melange_export_names, module.__all__, {"i":"i"},
                {"Alias":(lambda:module.Alias, False, ("test","Alias"))}, {})

    caml_module.complete_unit(vars(source), {}, {"M":erased})
    assert source.M is not module
    assert source.M._mel_runtime_fields == ("i",)
    assert c.caml_equal(source.M, (1,))
    assert caml_hash(10,100,0,source.M) == caml_hash(10,100,0,(1,))


@pytest.mark.parametrize("base", [Exception, BaseException])
def test_callable_foreign_exception_identity(base):
    from melange_runtime.caml_exceptions import foreign_error
    from melange_runtime.caml_hash import caml_hash

    class E(base):
        def __call__(self):
            raise AssertionError("opaque exception was called")

    a, b = E(), E()
    x, y = foreign_error(a), foreign_error(b)
    assert c.caml_equal(x,x)
    assert not c.caml_equal(x,y)
    assert c.caml_notequal(x,y)
    assert c.caml_compare(x,x) == 0
    order = c.caml_compare(x,y)
    assert order in (-1,1)
    assert c.caml_compare(y,x) == -order
    for seed in (0,42):
        assert caml_hash(10,100,seed,x) == caml_hash(10,100,seed,foreign_error(a))
        assert caml_hash(10,100,seed,x) == caml_hash(10,100,seed,x.value)
        assert isinstance(caml_hash(10,100,seed,y), int)
        assert caml_hash(10,100,seed,a) == caml_hash(10,100,seed,base())


@pytest.mark.parametrize("name", ["Not_found", "Failure", "Stdlib.Exit/1", "dynamic"])
def test_exported_exception_constructor_slots(name):
    from melange_runtime import caml_exceptions as exn, caml_ref
    from melange_runtime.caml_hash import caml_hash
    if name == "dynamic":
        identifier = exn.create("Test.ExportedSlot")
    else:
        identifier = exn.nullary(name)["MEL_EXN_ID"]
    assert isinstance(identifier, exn._ExnId)
    assert isinstance(identifier, str)
    assert identifier == str(identifier)
    value = exn.nullary(identifier)
    module = (identifier,)
    assert c.caml_equal(identifier,value)
    assert c.caml_compare(identifier,value) == 0
    assert c.caml_equal(module,caml_ref.make(value))
    for seed in (0,42):
        assert caml_hash(10,100,seed,module) == caml_hash(10,100,seed,caml_ref.make(value))
    text = str(identifier)
    assert not c.caml_equal(identifier,text)
    assert c.caml_compare(identifier,text) < 0
    # A user string with the same spelling is still a string, never a slot.
    from melange_runtime.caml_hash import caml_string_hash
    assert caml_hash(10,100,0,text) == caml_string_hash(0,text)


def test_predefined_exported_slot_order_and_alias():
    from melange_runtime import caml_exceptions as exn
    from melange_runtime.shim import Stdlib
    for name in exn._predefined_values:
        assert isinstance(exn.builtin_id(name), exn._ExnId)
    assert isinstance(Stdlib._exit_id, exn._ExnId)
    first = exn.builtin_id("Not_found")
    second = exn.create("Test.AfterBuiltin")
    assert c.caml_compare((first,),(second,)) < 0
    assert c.caml_equal((first,),(exn.builtin_id("Not_found"),))
