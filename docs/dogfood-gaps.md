<!-- SPDX-License-Identifier: MIT -->

# Dogfooding gaps

## v0.2 follow-up gap list

| Category | Affected scripts | Gap and reproducer | Current workaround | v0.2 follow-up |
| --- | --- | --- | --- | --- |
| FFI | M9.1, M9.2, M9.3 | [Python keyword arguments](#ffi--python-keyword-arguments) are passed positionally by foreign bindings. | Python launcher adapters supply kwargs for argparse and directory creation. | Add explicit keyword bindings for foreign functions and methods. |
| FFI | M9.1, M9.2 | [Foreign exception hierarchy](#ffi--foreign-exception-hierarchy) checks require the original exception because `Py.Exn.name` returns the concrete class name. | Launcher adapters run Python's `isinstance` on the original exception. | Expose a supported subclass-aware type test for `Py.Exn.t`. |
| FFI | M9.1, M9.2, M9.3 | [Python callers receive `CamlError`](#ffi--unwrapping-python-exceptions) when a `Py.Exn.Error` crosses back into Python. | Launchers recognize the exception constructor and re-raise the original Python exception with the wrapper suppressed. | Add a supported Python helper to recover the underlying exception. |
| FFI | M9.1, M9.2, M9.3 | [Lone surrogates](#ffi--python-strings-with-lone-surrogates) outside the surrogateescape range fail when OCaml string operations encode them. | Keep foreign paths and diagnostics in Python text operations. | Add a foreign text type with explicit, checked conversion to OCaml strings. |
| FFI | M9.2 | [`Py.Exn.message` coalesces adjacent surrogateescape code points](#ffi--exception-message-surrogateescape-coalescing) when their bytes form valid UTF-8. | Retrieve the original message with Python's `str` and format it with Python text operations. | Expose a foreign-text exception message accessor that preserves every code point. |
| Tooling | M9.1, M9.2 | [Installed `melpy dune-rules` omits the `Py` library](#tooling--generated-rules-and-the-py-library). | Declare the interface, CMJ and Python module explicitly in the checkout's Dune rules. | Add a `Py` library opt-in to the installed rule generator. |
| Stdlib | M9.1 | [`String.split_on_char` re-encodes the input at every byte lookup](#stdlib--splitting-utf-8-text-scales-quadratically), so work grows quadratically. | Use Python's string split and keep the newline and header checks in OCaml. | Encode once and split the resulting buffer in linear time. |

Across the baseline checker (M9.1), suite report generator (M9.2) and
documentation link checker (M9.3), dogfooding surfaced **zero compiler
code-generation bugs** and **zero missing OCaml Stdlib modules/functions**.
Existing FFI bindings handled third-party `markdown_it`, `HTMLParser` instance
callbacks via `py.set`, `os.walk` pruning via `operator.setitem` with a full
slice, and calls into `tomllib`, `json`, `re`, `unicodedata`, `urllib.parse`,
`pathlib` and `argparse`. The table records the specific calls that required
adapters.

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

### FFI · Unwrapping Python exceptions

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
[exception hierarchy adapter](#ffi--foreign-exception-hierarchy) and
[unwrapping adapter](#ffi--unwrapping-python-exceptions) for CLI error handling.
The OCaml code keeps foreign diagnostics in Python text
for regex offsets, slicing, joining and ordering, which preserves
[lone surrogates from JSON](#ffi--python-strings-with-lone-surrogates) until the
same filesystem or encoding operation as the reference. The Dune rule reuses
the explicit [Py library dependencies](#tooling--generated-rules-and-the-py-library).

### FFI · Exception message surrogateescape coalescing

```ocaml
external load_json_string : string -> string = "loads" [@@py.module "json"]
external value_error : string -> Py.Exn.t = "ValueError" [@@py.module "builtins"]
let message () = Py.Exn.message (value_error (load_json_string {|"\udcc3\udca9"|}))
```

From Python, call `message(None)`. The expected string contains the code
points U+DCC3 and U+DCA9. The actual result is `é` because the
UTF-8/surrogateescape round trip decodes their bytes as one code point. This
also changed the diagnostic for an invalid result status on that JSON path.
The reference preserves both escapes in stderr. The OCaml handler obtains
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
[exception unwrapping](#ffi--unwrapping-python-exceptions).
The OCaml checker uses Python text operations on foreign paths and
destinations to preserve the code points described under
[lone surrogates](#ffi--python-strings-with-lone-surrogates).

The existing FFI can assign both MarkdownIt's `validateLink` and
`HTMLParser`'s `handle_starttag` on instances with `py.set`. The parser's
default enables character reference conversion. The OCaml callback selects
the destination attributes. Directory pruning uses `operator.setitem` with
a full slice to update the same list consumed by `os.walk`. No additional
compiler, Stdlib, FFI, or tooling gaps surfaced in this rewrite.
