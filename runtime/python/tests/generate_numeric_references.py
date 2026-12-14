# SPDX-License-Identifier: MIT
"""Regenerate: TMPDIR="$HOME/.cache/opam-tmp" python3 runtime/python/tests/generate_numeric_references.py
Runs: opam exec -- ocaml -noinit <temporary-reference.ml> (OCaml 5.3.0).
Coordinator decision (NAT-810): use the ocaml bytecode oracle's first NaN
operand in argument order for mixed-NaN FMA. IEEE 754 leaves selection among
multiple NaNs unspecified; ocamlopt can differ. Single-NaN signs remain exact.
Int32 is the native oracle for ADR 0002's 32-bit int/nativeint.
"""
import json
import random
from pathlib import Path
import subprocess
import tempfile

cases = []
def add(module, function, args, expression, kind="text"):
    cases.append(dict(module=module, function=function, args=args,
                      expression=expression, kind=kind))

def q(s):
    return json.dumps(s, ensure_ascii=False)

for function, native, suffix in [
    ("int_of_string", "Int32.of_string", "l"),
    ("int32_of_string", "Int32.of_string", "l"),
    ("int64_of_string", "Int64.of_string", "L"),
]:
    width = 64 if suffix == "L" else 32
    for s in ["0", "-1", "+42", "1_000", "1__", "0xff_00", "-0xffffffff",
              "0o777", "0b1010", "0u42", "_1", "-_1", "0x_", " 1", "1 ",
              "", "0b2", "1z", str(2**(width-1)), str(-2**(width-1)),
              "0u"+str(2**width-1), "0u"+str(2**width),
              "0x"+format(2**width-1,"x"), "0x"+format(2**width,"x")]:
        expression = f'{("Int64" if width == 64 else "Int32")}.to_string ({native} {q(s)})'
        add("format", function, [s], expression, "int")
# Preserve Failure spelling of int_of_string, whose target width differs from native.
for case in cases:
    if case["function"] == "int_of_string":
        case["expression"] = '(try '+case["expression"]+' with Failure _ -> failwith "int_of_string")'

for fn, suffix in [("format_int", "l"), ("int32_format", "l"),
                   ("nativeint_format", "l"), ("int64_format", "L")]:
    for fmt, n in [("%d", -(2**(63 if suffix=="L" else 31))), ("%u", -1),
                   ("%x", -1), ("%X", -1), ("%o", -1), ("%#x",0), ("%#o",0),
                   ("%.0d",0), ("%#.0o",0), ("%+08d",-12), ("%08.4d",12),
                   ("%-#10.4x",42), ("% 6i",42)]:
        native = "Int64" if suffix=="L" else "Int32"
        add("format",fn,[fmt,n], f'{native.lower()}_format {q(fmt)} ({n}{suffix})')
for s in ["1.0","-0.","-0.0","1e-5","1.5E+3","1_000.5_0","0x1.8p1",
          "0x1_a.b_cp-2","0X1.AP+2","0x1p-1022","0x1p-1074",
          "0x1.fffffffffffffp+1023","-0x0p0","inf","-infinity","+INF",
          "nan","-nan","+NAN"," 1","1 ","_1","0x_1","","0x1p","é","1e9999"]:
    add("format","float_of_string",[s],f'float_of_string {q(s)}',"float")
# Native hex parsing has separate bounded-significand and strtod paths.
for s in [
    "0x1.00000000000011p-1023", " 0x1.00000000000011p-1023",
    "0x1p 3", "0x1p\t-3", "0x1p\n+3", " 0x1p 3", " 0x1p3",
    "0x1p+ 3", "0x1p3 ", "-0X1.Ap 3", "0x1p_ _3",
    "nan(0x123)", "-nan(0x123)", "+NaN(123)", "nan(0123)",
    "nan(0)", "nan(foo)", "nan(0129)", "nan(0x)",
    "nan(18446744073709551615)", "nan(18446744073709551616)",
    "nan(0x123ffffffffffffffffffff)", "nan(0x8000000000000)",
]:
    add("format", "float_of_string", [s], f'float_of_string {q(s)}', "float")
rng = random.Random(810)
# Dense subnormal ties and adjacent boundaries, plus long significand tails.
hex_inputs = [
    f"{sign}0x1.{tail}p{exp}"
    for sign in ["", "-"]
    for exp in [-1022, -1023, -1024, -1074, -1075, -1076]
    for tail in ["0000000000000", "00000000000010", "00000000000011",
                 "0000000000000f", "fffffffffffff", "fffffffffffff1"]
]
hex_inputs += [
    f"{rng.choice(['', '-'])}0x{rng.randrange(1, 16):x}."
    f"{rng.getrandbits(76):019x}p{rng.randint(-1100, -1020)}"
    for _ in range(400)
]
for s in hex_inputs:
    add("format", "float_of_string", [s], f'float_of_string {q(s)}', "float")
for fmt in ["%g","%.12g","%e","%E","%f","%F","%G","%+012.3f","%#12.0g","%-12.3e",
            "%lf","%+.2le","%lg","%lE","%lG","%lF","%la","%lA"]:
    for value in ["0.","-0.","1.","1.23456789","infinity","neg_infinity","nan"]:
        add("format","format_float",[fmt, value],f'ff {q(fmt)} ({value})')
for value in ["0.","-0.","1.","1.5","0x1.fffffffffffffp+0","0x1p-1074","infinity","neg_infinity","nan"]:
    for precision in [-1,0,1,13,14]:
        for style in ["-","+"," "]:
            add("format","hexstring_of_float",[value,precision,ord(style)],
                f"hx ({value}) ({precision}) '{style}'")
for value in ["-0.", "1.5", "0x1p-1074", "infinity", "nan"]:
    # CamlinternalFormat implements %H by uppercasing the primitive's text.
    add("format", "hexstring_of_float_upper", [value, -1, ord("-")],
        f'Printf.sprintf "%H" ({value})')
for fn, values in {
    "sqrt":["-1.","-0.","4."], "log":["0.","-1.","infinity"],
    "log10":["0.","-1.","neg_infinity"], "log2":["0.","-1.","8."],
    "exp":["1000.","neg_infinity"], "exp2":["1024.","-1074."],
    "expm1":["1000.","-0."], "log1p":["-1.","-2.","-0."],
    "acos":["2.","-2.","infinity","neg_infinity","1."], "asin":["2.","-2.","infinity","neg_infinity","-0."], "acosh":["0.","1."],
    "asinh":["neg_infinity","-0."], "atanh":["-1.","1.","2."],
    "cbrt":["-8.","-0."], "sinh":["-1000.","1000."],
    "cosh":["1000."], "tanh":["neg_infinity"], "erf":["infinity"],
    "erfc":["neg_infinity"], "sin":["infinity"],"cos":["infinity"],
    "tan":["infinity"],"atan":["infinity"],
    "round":["0.5","-0.5","2.5","-2.5","-0.1","0x1.fffffffffffffp-2"],
    "trunc":["-0.5","1.9","infinity"],"ceil":["-0.5"],"floor":["-0."],
}.items():
    for v in values:
        add("float",fn,[v],f'Float.{("pow" if fn=="power" else fn)} ({v})',"float")
for fn, value in [
    ("sqrt", "neg_infinity"), ("log", "neg_infinity"),
    ("log2", "neg_infinity"), ("log1p", "neg_infinity"),
    ("acosh", "neg_infinity"), ("atanh", "-2."),
    ("atanh", "infinity"), ("atanh", "neg_infinity"),
    ("sin", "neg_infinity"), ("cos", "neg_infinity"), ("tan", "neg_infinity"),
]:
    add("float", fn, [value], f"Float.{fn} ({value})", "float")
for fn, args, expr in [
    ("fmod",["1.","0."],"Float.rem 1. 0."),
    ("power",["-2.","0.5"],"Float.pow (-2.) 0.5"),
    ("power",["-0.","-3."],"Float.pow (-0.) (-3.)"),
    ("copysign",["0.","-1."],"Float.copy_sign 0. (-1.)"),
    ("atan2",["-0.","-1."],"Float.atan2 (-0.) (-1.)"),
    ("hypot",["infinity","nan"],"Float.hypot infinity nan"),
    ("nextafter",["0.","1."],"Float.next_after 0. 1."),
    ("ldexp",["-1.",1024],"Float.ldexp (-1.) 1024"),
    ("fma",["0x1.0000000000001p0","0x1.fffffffffffffp-1","-1."],
     "Float.fma 0x1.0000000000001p0 0x1.fffffffffffffp-1 (-1.)"),
    ("fma",["-0.","1.","-0."],"Float.fma (-0.) 1. (-0.)"),
    ("fma",["infinity","0.","1."],"Float.fma infinity 0. 1."),
]:
    add("float",fn,args,expr,"float")
for values in [
    ["1e308", "2.", "-1e308"],
    ["1e308", "2.", "neg_infinity"], ["-1e308", "2.", "infinity"], ["-1e308", "2.", "-1e308"],
    ["1e308", "2.", "1e308"], ["0x1p-1074", "0.5", "0."],
    ["-0x1p-1074", "0.5", "-0."], ["0.", "-1.", "-0."],
    ["-0.", "-1.", "-0."], ["1.", "1.", "-1."],
    ["infinity", "1.", "neg_infinity"], ["nan", "0.", "1."],
    ["0.", "infinity", "nan"], ["0.", "infinity", "-.nan"],
    ["infinity", "0.", "nan"], ["-.nan", "1.", "nan"],
    ["nan", "-.nan", "1."], ["1.", "-.nan", "1."],
]:
    add("float", "fma", values,
        "Float.fma " + " ".join(f"({v})" for v in values), "float")
for values in [
    ["0.", "infinity", "qnan"], ["0.", "infinity", "-.qnan"],
    ["qnan", "-.qnan", "1."], ["-.qnan", "qnan", "1."],
    ["-.qnan", "1.", "qnan"], ["1.", "qnan", "-.qnan"],
]:
    add("float", "fma", values,
        "Float.fma " + " ".join(f"({v})" for v in values), "float")
for values in [["0.", "0."], ["-0.", "0."], ["-.qnan", "0."]]:
    add("float", "div", values,
        f"({values[0]}) /. ({values[1]})", "float")
add("float", "fmod", ["infinity", "1."], "Float.rem infinity 1.", "float")
for n in [0, 1, -1, -2147483648, 2147483647]:
    add("format", "string_of_int", [n], f"Int32.to_string ({n}l)")
for v in ["-0.","0.","nan","-.nan","neg_infinity"]:
    add("float","signbit",[v],f'string_of_bool (Float.sign_bit ({v}))',"bool")

header = '''
let qnan = float_of_string "nan"
external int32_format : string -> int32 -> string = "caml_int32_format"
external int64_format : string -> int64 -> string = "caml_int64_format"
external ff : string -> float -> string = "caml_format_float"
external hx : float -> int -> char -> string = "caml_hexstring_of_float"
let emit f = try Printf.printf "%S\\n" (f ()) with Failure s -> Printf.printf "%S\\n" ("Failure:" ^ s)
'''
lines = []
for c in cases:
    expression = c["expression"]
    if c["kind"] == "float":
        expression = f'Printf.sprintf "%016Lx" (Int64.bits_of_float ({expression}))'
    lines.append(f'let () = emit (fun () -> {expression})')
with tempfile.TemporaryDirectory() as directory:
    source = Path(directory)/"reference.ml"
    source.write_text(header+"\n".join(lines)+"\n")
    version = subprocess.check_output(["opam","exec","--","ocaml","-version"],text=True)
    assert "5.3.0" in version, version
    output = subprocess.check_output(["opam","exec","--","ocaml","-noinit",str(source)],text=True)
for case, line in zip(cases, output.splitlines(), strict=True):
    case["expected"] = json.loads(line)
Path(__file__).with_name("numeric_references.json").write_text("[\n" + ",\n".join(json.dumps(c) for c in cases) + "\n]\n")
print(f"Generated {len(cases)} native OCaml 5.3 cases")
