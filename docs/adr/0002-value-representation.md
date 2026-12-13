# ADR 0002: Python representation of OCaml values

## Status

Proposed for independent review in NAT-763. This is the representation contract
for the Python 3.12+ backend and its runtime, not a claim that all operations
below are already implemented. Compiler sources and runtime implementations are
outside this documentation change.

## Context

The [technical decisions](https://linear.app/scull7/document/melange-python-technical-decisions-e9ac58202061)
choose Python values while retaining OCaml arithmetic, byte strings, option
nesting, and structural operations. Python equality, dictionary ordering by key,
randomized `hash`, and `bool` being a subclass of `int` cannot implement that
contract directly.

The source pin is Melange 7.0.1-53,
`ddc1436070616766f45e5000b7822c7156c36515`, with compiler libraries
`7bac456ba90ad3252a9afda6cf304a06bc8baf09`; see
[UPSTREAM.md](../../compiler/UPSTREAM.md). Python consumes **grouped Lam**, after
conversion from compiler-library Lambda. The following are authoritative:

- [lam.ml](../../compiler/jscomp/core/lam.ml): constants, functions with `arity`,
  applications, switches with separate constant and block cases, and modules.
- [lam_primitive.ml](../../compiler/jscomp/core/lam_primitive.ml) and
  [lam_compile_primitive.ml](../../compiler/jscomp/core/lam_compile_primitive.ml):
  primitive signatures and the existing JavaScript lowering.
- [lam_constant.ml](../../compiler/jscomp/common/lam_constant.ml),
  [lam_tag_info.ml](../../compiler/jscomp/common/lam_tag_info.ml), and
  [lam_compat.ml](../../compiler/jscomp/core/lam_compat.ml): actual constant,
  block, and field metadata. `lam_constant.ml` is in `common/`, not `core/`.
- [lam_convert.cppo.ml](../../compiler/jscomp/core/lam_convert.cppo.ml) and
  [lam_constant_convert.cppo.ml](../../compiler/jscomp/core/lam_constant_convert.cppo.ml):
  conversion of source tags, options, extension slots, and polymorphic variants.
- [js_exp_make.ml](../../compiler/jscomp/core/js_exp_make.ml),
  [js_dump.ml](../../compiler/jscomp/core/js_dump.ml), and
  [js_dump_lit.ml](../../compiler/jscomp/core/js_dump_lit.ml): field positions
  and emitted keys; these distinguish an IR fact from a JavaScript optimization.
- [caml_option.ml](../../compiler/jscomp/runtime/caml_option.ml) and
  [caml_exceptions.ml](../../compiler/jscomp/runtime/caml_exceptions.ml): option
  depth and generative exception IDs.

Three names sometimes used in task descriptions do **not** exist in this pin:
`Blk_constructor_ext`, `Blk_constructor_inlined`, and `Pmakemutable`. Their
actual counterparts are `Blk_extension` / `Blk_record_ext`,
`Blk_record_inlined`, and `Pmakeblock (..., Mutable)` respectively. Lists reach
grouped Lam as `Blk_constructor` named `::`, with `Fld_cons` accesses, rather
than as an inline record. Keep these distinctions in the Python lowering.

## Decision

### Scalars and arithmetic

| OCaml type | Python representation | Example of Python output |
| --- | --- | --- |
| `int` | signed 32-bit Python `int` | `i = -2147483648` |
| `int32` | signed 32-bit Python `int` | `i32 = 2147483647` |
| `nativeint` | signed 32-bit Python `int`, independent of host width | `ni = -1` |
| `int64` | signed 64-bit Python `int` | `i64 = -9223372036854775808` |
| `float` | binary64 Python `float` | `f = 1.5` |
| `bool` | Python `bool` | `b = True` |
| `char` | Python `int` in 0..255 | `ch = 255` |
| `unit` | Python `None` | `u = None` |

Integer-producing arithmetic normalizes with `wrap(x, 32)` or `wrap(x, 64)`.
Do not wrap `char` operations into arbitrary integers; checked character
construction rejects values outside 0..255 with OCaml `Invalid_argument`.

```python
def wrap(x, width):
    return ((x + (1 << (width - 1))) % (1 << width)) - (1 << (width - 1))


def trunc_div_nonzero(a, b, width):
    q = abs(a) // abs(b)
    return wrap(-q if (a < 0) != (b < 0) else q, width)

assert wrap(2147483647 + 1, 32) == -2147483648
assert trunc_div_nonzero(-7, 3, 32) == -2
```

The public division and remainder helpers check zero first and raise OCaml
`Division_by_zero`. Remainder is `wrap(a - q * b, width)` with the quotient
truncated toward zero; its sign follows the dividend. Minimum integer divided
by -1 wraps to the minimum integer. No floating conversion is used for integer
division. Bit operations and shifts use the chosen width, including unsigned
right shift through an unsigned mask.

Float helpers preserve IEEE-754 infinities, signed zero, and NaNs. Python `/`
and `math` exceptions need adaptation where OCaml produces infinity or NaN
(e.g. floating division by zero); do not turn those into integer
`Division_by_zero`. `Const_js_true` / `Const_js_false` become `True` / `False`.
`Const_js_undefined { is_unit = true }` becomes Python `None`; the false flag
for OCaml option `None` becomes `NONE`. JavaScript null/undefined FFI constants
are not additional OCaml scalar types; JavaScript-only primitives require a
source diagnostic.

### Strings and bytes

An OCaml string is a Python `str` in canonical UTF-8/`surrogateescape` form.
For an OCaml byte sequence `raw`, its representation is exactly
`raw.decode("utf-8", "surrogateescape")`. Its bytes are exactly
`s.encode("utf-8", "surrogateescape")`. These operations preserve every byte,
including NUL and invalid UTF-8. There is no Unicode normalization.

```python
raw = b"A\x00\xc3\xa9\xff"
s = "A\x00\u00e9\udcff"
assert s == raw.decode("utf-8", "surrogateescape")
assert s.encode("utf-8", "surrogateescape") == raw
length = len(s.encode("utf-8", "surrogateescape"))  # 5, not len(s)
char_at_2 = s.encode("utf-8", "surrogateescape")[2]  # 195
buf = bytearray(b"A\x00\xc3\xa9\xff")
text = bytes(buf).decode("utf-8", "surrogateescape")
copy = bytearray(text.encode("utf-8", "surrogateescape"))
```

Length, indexing, substring offsets, blits, iteration over characters, search,
equality, ordering, and hashing operate on **bytes**, with unsigned byte codes.
A substring may split a UTF-8 character: slice the encoded bytes then decode
again. Concatenation also concatenates bytes then decodes; concatenating two
Python strings can otherwise leave noncanonical surrogate sequences. Checked
indexing raises OCaml `Invalid_argument`, not Python `IndexError`.

OCaml `bytes` is a mutable `bytearray`; float arrays and bytes do not share a
representation. `Bytes.of_string` and `Bytes.to_string` copy, using the conversions
above. Immutable Python `bytes` is only an intermediate/boundary object.
Python text entering the FFI is encoded then decoded to canonical form; reject
unencodable surrogates outside U+DC80..U+DCFF as a boundary conversion error.
Binary input uses `bytearray`.

Emit literals by decoding the original OCaml bytes and escaping the resulting
code points as a valid Python string literal. Escape quotes, backslashes,
control characters, NUL, and surrogate code points (`\udcXX`); use `\u`/`\U`
when needed. Do not translate byte 0xFF to `"\xff"` (that encodes as C3 BF).
The `s` literal above demonstrates correct output. The Lam `unicode` flag
cannot bypass OCaml byte operations; the Python text FFI is the text interface.

### Options

`melange_runtime.caml_option.NONE` is one process-wide singleton, distinct from
Python `None`. An option box is a private immutable `SomeBox` with a
nonnegative integer `depth`. It is not a dictionary with a user-visible marker
key. `SomeBox(0)` means `Some NONE`; increasing the depth adds one `Some`.
All imports must use the same runtime module and classes.

The following is the concrete runtime contract, shown as standalone Python;
production exports have the same behavior and are imported from `caml_option`.

```python
from dataclasses import dataclass

NONE = object()

@dataclass(frozen=True, slots=True)
class SomeBox:
    depth: int

    def __post_init__(self):
        if type(self.depth) is not int or self.depth < 0:
            raise ValueError("invalid option depth")


def some(x):
    if x is NONE:
        return SomeBox(0)
    if type(x) is SomeBox:
        return SomeBox(x.depth + 1)
    return x


def val_from_option(x):
    # Precondition: x represents Some, not NONE.
    if type(x) is SomeBox:
        return NONE if x.depth == 0 else SomeBox(x.depth - 1)
    return x

none = NONE                         # None
some_unit = some(None)              # Some () -> Python None
some_none = some(NONE)              # Some None -> SomeBox(0)
some_some_x = some(some(7))         # Some (Some 7) -> 7
some_some_unit = some(some(None))   # Some (Some ()) -> Python None
some_some_none = some(some(NONE))   # Some (Some None) -> SomeBox(1)
assert none is not some_unit
assert val_from_option(some_none) is NONE
assert val_from_option(some_some_none) == SomeBox(0)
assert val_from_option(val_from_option(some_some_none)) is NONE
assert val_from_option(some_some_unit) is None
```

Ordinary payloads intentionally erase `Some`: `Some 7` and `Some (Some 7)`
have the same representation at different static types. This is safe because
extraction of either removes one logical layer at its own type. The encoding
preserves all observable absence tests at each depth, not a recoverable type
annotation. Never use Python truthiness or `x is None` as an OCaml option test.

| Grouped Lam primitive | Python rule / precondition |
| --- | --- |
| `Psome` | `some(x)`; inspect sentinel and box exactly once |
| `Psome_not_nest` | identity `x`, only with compiler proof that `x` is neither `NONE` nor `SomeBox` |
| `Pval_from_option` | `val_from_option(x)`; caller already established `Some`; remove one box level |
| `Pval_from_option_not_nest` | identity `x`, only with compiler proof that no box must be removed |
| `Pis_not_none` | `x is not NONE`, including `None` as present |

`Const_some` follows `Psome`. Source `Blk_some` / `Blk_some_not_nested`
are converted to these primitives before grouped Lam. The JavaScript runtime's
`MEL_PRIVATE_NESTED_SOME_NONE` depth algorithm motivates the box, but its
undefined/null tests are not Python option tests.

### Blocks, field order, and metadata

Tuples are Python `tuple`; arrays are mutable Python `list`. Both generic and
float arrays use this uniform representation, including `Const_float_array`.
Float-array operations still enforce float element semantics.

```python
pair = (7, "seven")
one_tuple = (7,)
array = [1, 2, 3]
float_array = [1.0, 2.5]
array[0] = 4
```

Records, variants, list nodes, and references use dictionaries. To retain Lam
field order and tags even through polymorphic calls, generated dictionaries
are instances of the following private `dict` subclass. Metadata is held in
slots, never in payload keys. This is one dictionary representation, not a
choice between arrays and dictionaries based on whether field names look like
integers. The metadata has no effect on field access or Python dictionary
printing. The runtime treats the descriptor as immutable after allocation.

```python
class Block(dict):
    __slots__ = ("ocaml_tag", "ocaml_fields", "ocaml_kind")

    def __init__(self, values, *, tag, fields, kind="fields"):
        super().__init__(values)
        self.ocaml_tag = tag
        self.ocaml_fields = tuple(fields)
        self.ocaml_kind = kind

record = Block({"z": 1, "a": 2}, tag=0, fields=("z", "a"))
record["a"] = 3  # a mutable OCaml field; never reorder/delete fields
ref_cell = Block({"contents": 7}, tag=0, fields=("contents",))
ref_cell["contents"] = 8
```

The helper is a required runtime interface, illustrated here before its
implementation. Compiler-produced `Block` instances must have precisely the
specified keys and descriptor; arbitrary FFI dictionaries must be converted
at the boundary, not inferred by looking for a key named `TAG`. Updating a
mutable field changes only its value. Record copies preserve the descriptor.
For `Blk_record names`, insert names in Lam array order, with exact spelling,
including numeric names and names that are Python keywords. `Pfield (i,
Fld_record {name; ...})` reads `r[name]`; `Psetfield` with `Fld_record_set name`
writes that key and returns unit. Position `i` identifies the same field in
the descriptor. Tuple/array fields instead use positional indexing.
`Fld_na` on a block uses descriptor position, never dictionary iteration order.
A reference is `Blk_record [|"contents"|]` with `Mutable`; assignment and
integer offset-reference operations preserve its identity.

### Ordinary variants and lists

Constant constructors use Lam's integer tags 0, 1, ... in constant-constructor
order. Block constructors have their own independently numbered tags.
`Blk_constructor` uses `"TAG"` plus `"_0"`, `"_1"`, ... in argument order.
`Blk_record_inlined` uses `"TAG"` plus its exact named fields in Lam order.
Keep `TAG` even for a single block constructor: Python does not adopt the
JavaScript switch/tag omission optimization.

```python
# type t = A | B | C of int * string | D of { mutable count : int }
a = 0
b = 1
c = Block({"TAG": 0, "_0": 7, "_1": "x"},
          tag=0, fields=("_0", "_1"))
d = Block({"TAG": 1, "count": 3}, tag=1, fields=("count",))
d["count"] = 4
empty_list = 0
xs = Block({"hd": 1, "tl": Block({"hd": 2, "tl": 0},
                               tag=0, fields=("hd", "tl"))},
           tag=0, fields=("hd", "tl"))
```

`Pfield (i, Fld_variant)` addresses `"_i"`; `Fld_record_inline {name}` addresses `name`.
A cons is the special `Blk_constructor` named `::` with one nonconstant
constructor: omit `TAG`, use `hd` and `tl`, and use `Fld_cons` positions 0 and 1.
It is logically a tag-0 two-field block. It is not a Python `list`.

The pin can carry `mel.as` constructor modifiers and `mel.tag` attributes.
Those change JavaScript FFI layouts; the Python target's default OCaml layout
is the numeric contract above. Until a Python attribute specification supports
such overrides, diagnose them rather than silently emitting a conflicting
shape. Ordinary field names from Lam remain exact. In particular, reject an
inline constructor field colliding with the reserved `TAG` key.

### Polymorphic variants

Use the **tag actually present in grouped Lam**, not a recomputed Python hash.
There is an important pin-specific qualification to the phrase “Lam hash tag”:
compiler-library Lambda has an integer polymorphic-variant hash, but conversion
replaces a constant `Pt_variant {name}` with `Const_pointer name`, and a
`Blk_poly_var name` payload's first argument with `Const_string name`.
Consequently this pin's grouped Lam tag is a **string name**. It is not an
integer, and the backend must not pretend the discarded integer is still
an argument. `js_dump_lit.ml` defines the exact keys `"NAME"` and `"VAL"`.
The unrelated `HASH` record in `caml_option.ml` is not the printer contract.

Keep those Lam names in a lightweight `_PolyTag(str)` for constant variants,
and in `NAME` for payload variants. Tag metadata supplies native OCaml ordering
without changing the Lam name or confusing a constant variant with an ordinary
OCaml string. `_PolyBlock` is a private subclass of the dictionary `Block`
above. Its descriptor kind `poly_variant` distinguishes the logical hash field
from an ordinary record with fields named `NAME` and `VAL`. These helpers are
required runtime interfaces; the following concrete example also gives an
executable comparison model for variants with integer/tuple payloads.

```python
def hash_variant(name):
    h = 0
    for byte in name.encode("utf-8", "surrogateescape"):
        h = (223 * h + byte) & 0x7fffffff
    return h - 0x80000000 if h > 0x3fffffff else h


class _PolyTag(str):
    __slots__ = ("_ocaml_hash",)

    def __new__(cls, name):
        value = super().__new__(cls, name)
        value._ocaml_hash = hash_variant(name)
        return value


class _PolyBlock(Block):
    __slots__ = ()

    def __init__(self, name, value):
        super().__init__({"NAME": str(name), "VAL": value},
                         tag=0, fields=("NAME", "VAL"), kind="poly_variant")


poly_tag = _PolyTag
poly_block = _PolyBlock


def compare(a, b):
    # Executable model for this example's subset; full runtime rules below.
    if a is b:
        return 0
    if type(a) is _PolyTag and type(b) is _PolyTag:
        return (a._ocaml_hash > b._ocaml_hash) - (a._ocaml_hash < b._ocaml_hash)
    if type(a) is _PolyTag and type(b) is _PolyBlock:
        return -1
    if type(a) is _PolyBlock and type(b) is _PolyTag:
        return 1
    if type(a) is _PolyBlock and type(b) is _PolyBlock:
        tags = compare(hash_variant(a["NAME"]), hash_variant(b["NAME"]))
        return tags if tags else compare(a["VAL"], b["VAL"])
    if type(a) is int and type(b) is int:
        return (a > b) - (a < b)
    if type(a) is tuple and type(b) is tuple:
        sizes = compare(len(a), len(b))
        if sizes:
            return sizes
        for x, y in zip(a, b):
            result = compare(x, y)
            if result:
                return result
        return 0
    raise TypeError("outside example comparison subset")


red = poly_tag("Red")  # constant polymorphic variant `Red
rgb = poly_block("Rgb", (255, 0, 0))  # `Rgb (255, 0, 0)
assert isinstance(red, str) and red == "Red"
assert hash_variant("B") == 66
assert hash_variant("AA") == 14560
assert compare(poly_tag("B"), poly_tag("AA")) == -1
assert compare(poly_tag("A"), poly_block("B", 0)) == -1
assert compare(poly_block("B", 0), poly_block("AA", 0)) == -1
assert compare(poly_block("B", 0), poly_block("B", 1)) == -1
```

The cached `_ocaml_hash` is immutable runtime metadata after construction.
`Fld_poly_var_tag` reads `NAME`; `Fld_poly_var_content` reads `VAL`.
String switches still compare exact Lam names, including source case. Generic
OCaml structural operations dispatch `_PolyTag` before ordinary `str`, rather
than inheriting Python's string equality/ordering/hash. Two constant variants
compare their signed 31-bit `Btype.hash_variant` integers; constant variants
are logical immediates and always precede payload variant blocks. Two payload
variants have logical tag 0 and fields `(hash_variant(NAME), VAL)`, compared
in that order. Names with the same OCaml hash have the same logical tag;
frontend collision checks remain in force.

Both equality and hashing use these logical integer tags too: a constant
variant emits the integer hash token, while a payload variant emits a tag-0
two-field block with the integer hash and payload tokens. Ordinary strings
retain string tokens and byte ordering. `_PolyTag` remains a name string for
Python interoperability (`isinstance(v, str)` and `v == "B"` work naturally),
but these host operations are not OCaml structural operations. This preserves
native OCaml variant order, including `compare (`B) (`AA) = -1` and
`compare (`A) (`B 0) = -1`, while retaining the pinned grouped Lam names.

### Modules and functions

A compilation unit is a Python module. Imports reuse that module through
Python's module cache, so exports and exception IDs have one identity. Module
fields from `Blk_module` become `types.SimpleNamespace` attributes, in Lam
field order; this includes first-class modules and functor results. Preserve
that order in a private runtime module descriptor for structural traversal
(do not alphabetize attributes or include Python module bookkeeping).

```python
from types import SimpleNamespace
import types

compilation_unit = types.ModuleType("Example")  # model of generated Example.py
compilation_unit.answer = 42
first_class_module = SimpleNamespace(answer=42)

def functor(m):
    return SimpleNamespace(answer=m.answer + 1)

functor_result = functor(first_class_module)

def add(x, y):
    return x + y  # known arity 2; integer lowering adds wraparound as required

def make_adder(x):
    return lambda y: wrap(x + y, 32)

closure = make_adder(3)
```

These are standard Python callables with lexical closures. Retain Lam function
`arity` and application status. A known saturated call can call directly.
Unknown-arity calls use the Curry runtime to supply partial applications and
apply extra arguments to returned functions. Arity must come from compiler or
runtime metadata, not guessed from Python `__code__` (FFI callables need an
adapter). Labelled and optional arguments are positional in v0.1.0. No code
may raise Python's recursion limit; the tail-call pass and runtime handle
supported tail calls explicitly.

### Exceptions and extensible variants

An OCaml exception **value** is a dictionary block. Throwing it raises a Python
`CamlError(Exception)` with that value in `.value`. Matching handlers inspect
`.value`, not Python exception class names or `.args`. `Blk_extension {exn}`
uses constructor ID first, then `_1`, `_2`, ... (payload positions begin at 1,
not 0). `Blk_record_ext` uses ID first and then its exact `fields` names.
`exn=false` is an extensible variant value; it is not automatically raised.

The pin uses **`MEL_EXN_ID`**, not `RE_EXN_ID`. Both spellings must not coexist
as alternative keys. This ADR selects the pinned spelling for Python too.
`Pcreate_extension name` calls a process-wide runtime registry that increments
a counter for that name, starting at 1, and returns `name + "/" + str(counter)`.
The returned dynamic ID is a private `_ExnId(str)` carrying its monotonic
constructor ordinal. It retains ordinary string equality and hashing; no
process-global table retains dynamic IDs. Ordinal metadata is reclaimed with
the ID. Only predefined IDs have entries in the fixed ordinal table. Predefined IDs
also use `_ExnId`. When either kind of ID appears directly in a module runtime
field, comparison and hashing treat it as an Object_tag constructor slot, just
like a nullary exception value. An ordinary OCaml string with the same spelling
remains a plain string and retains byte-string comparison and hashing.
Each declaration evaluates it once. Functor-local declarations allocate on each
application. Re-export and exception aliasing reuse the exported ID, including
across compilation units; never recreate it in an importing unit. Built-in
exceptions use the single ID exported by the runtime (e.g. `Not_found`), not
a fresh suffix per import.

```python
class CamlError(Exception):
    def __init__(self, value):
        self.value = value
        super().__init__(value["MEL_EXN_ID"])

# Output after E's declaration has allocated the ID "Example.E/1":
e_id = "Example.E/1"
e = Block({"MEL_EXN_ID": e_id, "_1": 7},
          tag=0, fields=("MEL_EXN_ID", "_1"))
record_exn = Block({"MEL_EXN_ID": "Example.Detail/1", "reason": "bad"},
                   tag=0, fields=("MEL_EXN_ID", "reason"))
try:
    raise CamlError(e)
except CamlError as caught:
    assert caught.value["MEL_EXN_ID"] == e_id
```

Constructor-ID matching in `lam_convert.cppo.ml` uses `Pfield (0,
Fld_record {name = "MEL_EXN_ID"; ...})`. It accesses the ID key. Extension
payload accesses use `Fld_extension` at positions 1 onward to access `_i`;
if a positional ID read is needed, position 0 must map to the ID key too.
`Fld_record_extension` and its setter use the named payload field. The
constructor slot has extension identity semantics, not ordinary string payload
semantics, although the registry exposes its ID as a string. Runtime built-ins
must also share those identities across imports. Foreign Python `Exception`
instances are converted once at the FFI boundary to OCaml `Py.Exn.Error`, with
the original exception as an opaque payload for re-raising/inspection. Existing
`CamlError` values pass through. Catch `Exception`, never `BaseException`:
`KeyboardInterrupt` and `SystemExit` propagate unchanged.

### Structural equality, comparison, and physical equality

All rules below apply to supported OCaml values. Raw foreign objects require a
boundary adapter; `Obj.magic` comparisons between unrelated source types are
outside the contract. Erasure means `int`, `int32`, `int64`, `nativeint`, and
`char` cannot be distinguished when their Python integer values coincide.
Likewise erased `Some` levels cannot be reconstructed from an ordinary payload.
No comparison or hash may invent such type information.

Dispatch on exact scalar types: test `type(x) is bool` separately from
`type(x) is int`. Never let `True == 1` or `False == 0` establish OCaml equality
between representation categories. Dispatch `_PolyTag` before ordinary strings
and `_PolyBlock` before generic dictionary traversal.

`caml_compare` first tests `a is b` **at every recursively visited pair** and
returns 0 on identity, including closures and containers. Only after that
shortcut does a visited functional value raise OCaml
`Invalid_argument "compare: functional value"`. Thus both `compare f f` and
`compare (f, 1) (f, 1)` return 0: even distinct tuples reach the same closure
and take the recursive identity shortcut. Distinct closures at an otherwise
visited comparison raise. Fields after a decisive difference need not be
visited.

`caml_equal` (OCaml `=`) has **no identity shortcut** for functions or
containers. A visited closure raises
`Invalid_argument "compare: functional value"`, including `f = f` and
`(f, 1) = (f, 1)`. These four results and the exact exception message were
verified in the pinned OCaml 5.3.0 switch. Native OCaml's equality and Melange's
JavaScript equality differ here: the pin's `caml_obj.ml` starts both functions
with a JavaScript identity shortcut. The Python contract retains native OCaml
functional equality and the shared native/Melange total-comparison shortcut.

Structural equality `=` follows these rules:

1. Scalars of the same category compare by value; unit equals unit. `NONE`
   equals only itself. Boxes compare by `depth`; no box equals `NONE` or an
   unboxed payload. Booleans equal only booleans, integers only integers, and
   floats only floats. Float NaN is unequal to everything, including itself;
   +0.0 and -0.0 are equal.
2. Strings compare encoded byte sequences; bytes compare their byte contents.
   Strings and bytes are separate categories. Neither uses Python Unicode
   equality as the definition.
3. Blocks must have equal logical tags and field counts, then equal fields in
   descriptor order. Names of record fields are layout metadata, not additional
   OCaml values to compare. Tuple and array fields are visited by index. Lists
   visit head then tail; references visit contents. Extension values visit
   constructor ID then payload, with distinct generative IDs unequal.
4. Constant polymorphic variants equal each other by logical integer hash;
   they do not equal ordinary strings. Polymorphic payload variants use the
   logical hash field described above, then their payload. Module values traverse the ordered runtime field descriptor (excluding
   erased aliases), including after signature coercion. `CamlError` unwraps to its OCaml `.value` before comparison or hashing. Opaque
   Python exception payloads have identity equality only.

Do not delegate recursive equality to Python `list`, `tuple`, or `dict` equality:
Python may treat identical NaN elements as equal and use a different field
order. Do not shortcut identical containers before visiting their fields.
Thus a container containing NaN is unequal to itself under structural equality.

`compare` returns -1, 0, or 1. After its recursive identity shortcut, it uses
the field traversal above, with these rules:

- Integers use signed mathematical order; booleans use `False < True`.
  Float NaNs all compare as 0 to each other and less than every other float;
  -0.0 compares as 0 to +0.0. Other floats use numeric order. This is the
  deliberate difference between total comparison and `=` for NaN.
- Strings and bytearrays compare lexicographically by unsigned bytes, shorter
  prefix first. Option representation order is `NONE < SomeBox(0) <
  SomeBox(1) < ... < ordinary payload`. This preserves absent-before-present
  at each nest depth, including unboxed Python `None` for `Some ()`.
- For blocks, compare logical tags first, then field counts, then fields
  lexicographically in OCaml order. Arrays therefore compare length before
  elements. Modules use tag 0 and their ordered exported fields. A cons uses
  tag 0 and fields `(hd, tl)`; the immediate empty list precedes a cons.
  Ordinary variants compare constants before blocks, and tags within each
  constructor class. Polymorphic variants also compare constant immediates
  before payload blocks; within either class use signed OCaml variant hashes,
  then payload fields for blocks. Record field key spelling does not set the order.
- For remaining distinct representation categories use the fixed order:
  `NONE`, option box, unit, integer, constant polymorphic variant, float, block,
  boolean, string, bytearray,
  opaque foreign exception. Tuple, array, dictionary block, and module are
  logical blocks; equal tag/count/fields compare as 0 regardless of host
  container class. This also makes their structural equality agree. Foreign
  exception equality uses identity without registration. Ordering uses weakly
  registered identity ordinals when weak references are supported; otherwise
  it orders live identities by address without retaining objects or registry
  entries. Addresses never enter hashes, and no Python ordering operator is
  called on foreign objects. Cross-type source comparisons
  are not promised native OCaml results.

Physical equality `==` / `!=` is a separate primitive: scalar immediates use
category-aware value equality (with IEEE float equality and integer-hash
equality for constant polymorphic variants); allocated mutable
blocks, option boxes, arrays, modules, closures, and opaque foreign objects use
Python `is`. Tuple and string physical identity is allowed to depend on
allocation/sharing, as for immutable OCaml values; never promise that equal
strings or tuples are physically equal. Unit and `NONE` have separate singleton
identities. A physical comparison never recursively visits fields or raises
merely because its operand is a function.

Recursive traversal uses an explicit work stack, preserving the default Python
recursion limit. Structural equality and comparison on cycles may fail to
terminate as in OCaml; this ADR makes no totality promise for cyclic graphs.
The total-order promise covers finite supported nonfunctional values. Mutation
concurrent with traversal has no snapshot guarantee.

### Deterministic structural hashing

NAT-807 adopts the OCaml 5.3 **MurmurHash3 mixing and bounded breadth-first
traversal** contract for `caml_hash(count, limit, seed, obj)`. This supersedes
the earlier token-stream/FNV proposal. Never use Python `hash`, `repr`,
dictionary key sorting, object addresses, or process-randomized seeds in a hash.
Equal supported values must hash equally, including across logical block
container classes. Mutation of a key after insertion is unsupported.

Initialize a 32-bit accumulator from `seed & 0xffffffff`. Start a queue with
the root, including when `limit == 0`. Clamp negative limits and limits above
256 to 256; otherwise retain the given limit. This is a bound on the **total
queue entries**, not depth or a circular queue: consumed entries are not reused.
While the queue is nonempty and `count > 0`, process the next value:

- Integers mix their native tagged immediate `2*n + 1`, folded as
  `d ^ (d >> 32) ^ (d >> 63)` before taking the low 32 bits. Boolean values
  use immediate 0/1; unit and `NONE` use immediate 0. Constant polymorphic
  variants use their signed logical integer hash, never their string name.
- Strings and bytearrays mix their raw UTF-8/surrogateescape bytes in
  little-endian 32-bit chunks, followed by one zero-extended final partial
  chunk if present; finally XOR the byte length into the accumulator.
- Floats mix the low and high binary64 words, in that order. Normalize both
  zeros to bits 0 and all NaNs to `0x7ff0000000000001`.
- Logical blocks mix `(field_count << 10) | tag`, without decrementing
  `count`. Enqueue only the prefix of fields that fits the remaining total
  queue allowance. Discovering tag and size must not fetch payload fields;
  discarded children must not be read. Fields follow descriptor order,
  excluding record key names and representation-only `TAG` metadata.
- Modules are tag-0 blocks over their ordered **runtime** field descriptor
  `_mel_runtime_fields`, excluding erased module aliases. The public
  `__all__` export list is not a structural descriptor. Signature coercion
  preserves or replaces the runtime descriptor along with its view.
- Exception constructor slots mix their untagged constructor ordinal
  (using the same 32/64 folding). Nullary exceptions are slots; payload
  exceptions are tag-0 blocks beginning with the slot. Built-in ordinals
  match OCaml 5.3; generative constructor ordinals increase globally.
  `CamlError` unwraps to its `.value` before traversal.
- Functions mix the opaque constant 247; opaque foreign exception payloads
  mix 9. Hashing does not inspect closure code, environments or foreign
  objects; these values may collide.

Each scalar, slot, function or opaque foreign exception above decrements
`count` once; block headers do not. Nonpositive counts visit no values.
Bounded total enqueuing guarantees termination on cycles, including cycles
containing no meaningful leaf. A root block with limit 0 or 1 mixes its header
and reads no child. Sharing itself is not hashed.

All mixing uses unsigned 32-bit arithmetic. For each word `d`, multiply it by
`0xcc9e2d51`, rotate left 15 bits, multiply by `0x1b873593`, XOR into
`h`, rotate `h` left 13 bits, then set `h = h * 5 + 0xe6546b64`.
Finalization applies, in order: `h ^= h >> 16`, multiply by `0x85ebca6b`,
`h ^= h >> 13`, multiply by `0xc2b2ae35`, and `h ^= h >> 16`.
Return `h & 0x3fffffff`: a nonnegative 30-bit OCaml integer.

`caml_string_hash(seed, s)` performs the same seeded byte-string mixing and
finalization directly. It agrees with structural hashing of a string when the
meaningful count permits visiting that root. `Hashtbl.hash` uses count 10,
limit 100 and seed 0; `hash_param` passes its meaningful/total queue bounds
to this algorithm, not as a depth allowance.

ADR 0002 erases ordinary `Some` boxing, integer widths and float-array
specialization. Hash the retained runtime shape; do not invent erased type
information. `SomeBox(d)` retains a chain of tag-0 one-field blocks ending in
`NONE`. Arrays retain the ordinary tag-0 block shape, including float arrays.
Consequently selected retained shapes match native OCaml hash numbers, while
erased representations and opaque function markers need not. Generative
exception allocation order is part of execution. Results remain independent
of Python version and `PYTHONHASHSEED` for the same program and values.

Concrete vectors (`caml_hash(10, 100, 0, value)`):

| Value | Hash |
| --- | ---: |
| `0` | 129913994 |
| `1` | 883721435 |
| `-1` | 911466517 |
| `"hello"` | 840920576 |
| `(1, "abc")` | 136873487 |
| `0.0` or `-0.0` | 256347020 |
| any NaN | 841516429 |
| nullary `Failure` constructor slot | 142070460 |

Additionally, `caml_string_hash(42, "hello") == 65176872`, and
`caml_hash(10, 100, 0, CamlError(e)) == caml_hash(10, 100, 0, e)`.

## Consequences and validation

Generated values remain convenient Python values, but generic structural
operations require runtime traversal and layout metadata. FFI conversion must
preserve descriptors, byte-string canonicalization, shared exception IDs, and
the option singleton. Python built-in equality and hashes are not substitutes.
The private dictionary subclass avoids a global identity-to-layout table that
would retain every ordinary dictionary indefinitely.

Later compiler/runtime changes must test wraparound and division; all byte
values and split UTF-8 substrings; every option example above; Lam field access
and mutation; separate variant tag spaces; polymorphic name tags; cross-unit
and generative exceptions; arity adapters; bool/integer separation; NaNs inside
containers; field order where alphabetical order differs; deterministic hashes
under different `PYTHONHASHSEED` values; and bounded hashing of cycles. Record
observable differences from native OCaml in `docs/semantics.md` as the relevant
implementation lands. This ADR does not edit that parallel-owned file.
