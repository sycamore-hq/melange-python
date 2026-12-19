<!-- SPDX-License-Identifier: MIT -->

# Dogfooding gaps

## M9.1 Melange baseline checker

Build the checker from the repository root with
`dune build @dogfood/check_melange_baseline/py`. Run it with
`python3 dogfood/check_melange_baseline/check_melange_baseline.py`, using the
same flags and repo-relative defaults as the [reference script](../scripts/check_melange_baseline.py).
Run the [parity suite](../scripts/tests/test_check_melange_baseline.py) with
`PYTEST_ADDOPTS=--ignore=_build python3 -m pytest scripts/tests/test_check_melange_baseline.py`.
Each invocation compares the exit status, stdout, stderr and any output file
bytes before checking the original expectations.

### FFI · Python keyword arguments

```ocaml
type parser
external add_argument : parser -> string -> action:string -> unit =
  "add_argument" [@@py.send]
let add_update parser = add_argument parser "--update" ~action:"store_true"
```

The desired Python call is `parser.add_argument("--update", action="store_true")`.
The compiler passes `"store_true"` as a positional argument, so argparse treats
it as an option string and rejects it. The launcher registers that one option
through an adapter. For v0.2, consider explicit keyword argument bindings for
foreign calls and methods.

### FFI · Foreign exception hierarchy

```ocaml
external open_file : string -> unit = "open" [@@py.module "builtins"]
let read_missing () =
  try open_file "missing-file" with
  | Py.Exn.Error error -> assert (Py.Exn.name error = "OSError")
```

Handling `OSError` should include its subclasses. The public FFI exposes the
concrete name (`FileNotFoundError` here) and message. The launcher tests subclass
membership on the original Python exception carried by `Py.Exn.Error`, and the
OCaml handler formats the message with `Py.Exn.message`. For v0.2, expose a
supported foreign exception type test.

```ocaml
external load_json_string : string -> string = "loads" [@@py.module "json"]
external print : string -> unit = "print" [@@py.module "builtins"]
let main () = print (load_json_string {|"\ud800"|})
```

Call `main(None)` from Python with strict UTF-8 stdout. The `None` argument
supplies OCaml `unit`. The caller receives a `CamlError` for the
`Py.Exn.Error` constructor, and the wrapper's traceback includes the generated
module frame. The checker launcher identifies that constructor and re-raises
the original Python exception with the wrapper suppressed. The displayed
traceback contains launcher and `caml_ffi.py` frames. The exit code and final
`UnicodeEncodeError` diagnostic match the Python reference. Handled input
errors still use the OCaml handler and emit the same stderr bytes as the
reference. For v0.2, expose a supported way for Python callers to recover the
underlying exception.

### FFI · Python strings with lone surrogates

```ocaml
external load_json_string : string -> string = "loads" [@@py.module "json"]
let () = ignore (String.length (load_json_string {|"\ud800"|}))
```

Python's JSON decoder accepts this escaped code point. Passing that string to
OCaml byte operations raises `UnicodeEncodeError`: the UTF-8/surrogateescape
representation can encode only the surrogateescape range. The checker uses
Python text methods at the boundary for comparisons and joining of foreign
strings, so paths outside the TOML classification still receive the same
diagnostic as the reference. For v0.2, expose foreign text as a distinct type
with explicit, checked conversion to an OCaml string.

### Tooling · Generated rules and the Py library

```ocaml
external parse_int : string -> int = "int" [@@py.module "builtins"]
let parse s =
  try Some (parse_int s) with Py.Exn.Error _ -> None
```

An installed `melpy dune-rules` consumer needs the installed `Py` interface,
CMJ and Python module to build and run this example. The installed generator
tracks and adds only the `python/` library root, while the package installs
`Py` under `py/`. The checkout generator has `--py-library`. The checker uses
a Dune rule following the checkout pattern and declares those inputs
explicitly. For v0.2, let installed generated rules opt into the public
Python FFI library.

### Stdlib · Splitting UTF-8 text scales quadratically

```ocaml
let lines count =
  String.split_on_char '\n' (String.concat "" (List.init count (fun _ -> "tests/a.ml\n")))
```

Splitting should take time proportional to the input length. On the Python
target, each byte lookup re-encodes the entire string as UTF-8. The checker
uses Python's string split and keeps the newline and header checks in OCaml.
For v0.2, consider splitting a single encoded buffer in the Stdlib path.

No missing Stdlib features or compiler code generation bugs were found.

## M9.2 Suite report generator

Build with `dune build @dogfood/suite_report/py`. Run
`python3 dogfood/suite_report/suite_report.py` with the same flags as the
[reference script](../scripts/suite_report.py). The
[parity suite](../scripts/tests/test_suite_report.py) compares helper results,
validation errors, CLI exit status and output, and the bytes written to the
dashboard and summary files. For uncaught exceptions it compares the final
diagnostic line because traceback frames vary between implementations.

The launcher reuses the
[Python keyword argument workaround](#ffi--python-keyword-arguments) for
argument registration and parent-directory creation. It reuses the
[exception hierarchy and unwrapping adapter](#ffi--foreign-exception-hierarchy)
for CLI error handling. The OCaml code keeps foreign diagnostics in Python text
for regex offsets, slicing, joining and ordering, which preserves
[lone surrogates from JSON](#ffi--python-strings-with-lone-surrogates) until the
same filesystem or encoding operation as the reference. The Dune rule reuses
the explicit [Py library dependencies](#tooling--generated-rules-and-the-py-library).

The suite report exposed another case of the surrogate limitation in
`Py.Exn.message`. Its UTF-8/surrogateescape round trip can merge adjacent
low surrogates whose bytes form a valid UTF-8 sequence. For example, an
invalid result status for the JSON path `"\udcc3\udca9"` produced `é`
in stderr. The reference preserves both escapes. The OCaml handler obtains
the original Python string with `builtins.str` and joins it with the error
prefix and newline using Python text operations. Argparse then prints the
same stderr bytes as the reference. A future FFI text interface should let
callers retrieve exception messages without changing their code points.

## M9.3 Documentation link checker

Build with `dune build @dogfood/check_doc_links/py`. Run
`python3 dogfood/check_doc_links/check_doc_links.py` with the same options as
the [reference script](../scripts/check_doc_links.py). Run the
[parity suite](../scripts/tests/test_doc_links.py) with
`PYTEST_ADDOPTS=--ignore=_build python3 -m pytest scripts/tests/test_doc_links.py`.
The suite compares helper results, error types and messages, CLI exit status,
and stdout and stderr bytes. For uncaught Python exceptions it compares the
final diagnostic line because traceback frames differ between implementations.

The launcher reuses the
[Python keyword argument workaround](#ffi--python-keyword-arguments) for
argparse's `type` and `default` options. `Path.read_text` accepts the UTF-8
encoding as a positional argument. The launcher also reuses
[exception unwrapping](#ffi--foreign-exception-hierarchy).
The OCaml checker uses Python text operations on foreign paths and
destinations to preserve the code points described under
[lone surrogates](#ffi--python-strings-with-lone-surrogates).

The existing FFI can assign both MarkdownIt's `validateLink` and
`HTMLParser`'s `handle_starttag` on instances with `py.set`. The parser's
default enables character reference conversion. The OCaml callback selects
the destination attributes. Directory pruning uses `operator.setitem` with
a full slice to update the same list consumed by `os.walk`. No additional
compiler, Stdlib, FFI, or tooling gaps surfaced in this rewrite.
