<!-- SPDX-License-Identifier: MIT -->
# Ported Stdlib tests

Run `opam exec --switch=melange-python -- dune test tests/stdlib`.
The recursive `@runtest` alias (and `make test`) includes all four suites and
`import_all.t`. The Cram test derives all 45 imports from `docs/STDLIB_STATUS.md`,
requires exact coverage of `stdlib-py/dist/*.py` (apart from `__init__.py`),
and checks fresh interpreters plus sorted/reverse import orders. It rejects
empty modules and any import output, with PYTHONPATH unset and isolated Python.
Its manifest, checker, source inventory and built output are explicit Dune inputs.
The generated dist tree uses tests/mt-py/Mt and stdlib-py/dist, including
matching hidden CMJs. Execution unsets PYTHONPATH; no recursion limit is changed.
Regenerate rules with `python3 scripts/gen_py_rules.py --mt-library tests/stdlib`
inside the project opam switch.

List (4 cases), Array (11), and Hashtbl (3) are byte-identical upstream copies.
String retains 9 of 19 cases, for 27 retained cases in total. The four upstream
files have no copyright headers; their original bytes/notices are preserved.
In particular, long_length uses 30,000 elements, more_iterations inserts and
replaces 1,001 entries, and More_labels_regressionfix_374 uses MoreLabels.Hashtbl.

## Exclusions

All line numbers refer to the unchanged upstream source, not the port.
No other cases or code are removed or changed.

| Upstream file | Case or support declaration | Lines | Exact reason |
| --- | --- | --- | --- |
| compiler/jscomp/test/string_test.ml | string_of_char | 56 | JavaScript-only external String.fromCharCode; used by of_char and of_chars. |
| compiler/jscomp/test/string_test.ml | string_of_chars | 58 | Support function calls the excluded JavaScript-only string_of_char external. |
| compiler/jscomp/test/string_test.ml | split_empty | 78 | Calls Ext_string_test.split, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | split_empty2 | 79-81 | Calls Ext_string_test.split, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | rfind | 82 | Calls Ext_string_test.rfind, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | rfind_2 | 83 | Calls Ext_string_test.rfind, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | rfind_3 | 84 | Calls Ext_string_test.rfind, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | find | 85 | Calls Ext_string_test.find, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | find_2 | 86 | Calls Ext_string_test.find, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | find_3 | 87 | Calls Ext_string_test.find, an out-of-scope upstream helper outside Stdlib. |
| compiler/jscomp/test/string_test.ml | of_char | 88 | Calls the JavaScript-only String.fromCharCode external via string_of_char. |
| compiler/jscomp/test/string_test.ml | of_chars | 89 | Calls the JavaScript-only String.fromCharCode external via string_of_chars. |

Inspection of compiler/jscomp/test/ext_string_test.ml found OCaml implementations
of split/find/rfind, a dependency on Ext_bytes_test, and the runtime external
caml_string_length_based_compare. These eight helper cases are excluded because
they test that upstream helper, not because split/find/rfind are JavaScript-only.

## Hash probe

The unchanged hash case at compiler/jscomp/test/string_test.ml:90 expects
840920576. Native OCaml 5.3.0 (`String.hash "hello"`) and the compiled Python
String.hash both return 840920576. The case is retained without modification.
