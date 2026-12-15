<!-- SPDX-License-Identifier: MIT -->
# Melange suite classification and NAT-827 audit

The inventory covers every `.ml` below the pinned upstream
[source directory](../../compiler/jscomp/test/), including subdirectories.
The source pin is `ddc1436070616766f45e5000b7822c7156c36515`.
Classification describes release scope, not observed compiler success.
Compile errors, runtime errors, timeouts and recursion depth failures stay in
the applicable denominator; NAT-828 owns execution.

## Procedure

1. [classify_melange_tests.py](../../scripts/classify_melange_tests.py) sorts all
   source paths, blanks nested comments/strings/chars while preserving line
   positions, and records external primitive literals separately.
2. `ocamldep -modules -one-line` runs once over the original sources, without
   preprocessing, using OCaml 5.3 from the pinned switch. Free compilation-unit
   references identify imports, resolving functor/local-module scopes.
3. [melange_test_entrypoints.ml](../../scripts/melange_test_entrypoints.ml) uses
   compiler-libs to inspect eagerly executed assertions, suite registrations
   and output in imported modules. It does not count function, callback, lazy,
   class or functor bodies as executed tests. A separate AST pass finds concrete
   class declarations/object expressions (including deferred ones), without
   mistaking class types for runtime objects. New library rules use free
   unit references from ocamldep to retain locally shadowed module names.
4. Imported modules without standalone test entrypoints, plus Mt/Mt_global,
   are `support`. Unreferenced compile fixtures remain `applicable`, including
   empty files. A file with an authorized exclusion is `skip`; other tests
   are `applicable`. Support files never enter `test_total`.
5. Exclusions propagate transitively through source imports with a dependency
   path and original evidence. Mt/Mt_global are exempt because the Python Mt
   harness replaces them. The first matching exclusion supplies one primary
   reason, with a concrete token/primitive and source line. Helpers retain
   support status even when their implementation needs replacement.

The milestone's library limits are implemented using the final
[M5 scope table](../../docs/STDLIB_STATUS.md), [M6 Belt selection](../../belt-py/README.md),
and the [unsupported operations](../../docs/unsupported.md).
Rules are lexical screening plus parsed dependency/entrypoint analysis, not a
full typechecker; local shadowing and new PPX constructs need review when pins
change. Library module spelling alone must not justify future broad exclusions
without checking the source. A successful classification is no claim that a
selected API or generated program passes execution.

| Primary category | Authorized exclusion / evidence |
| --- | --- |
| raw_javascript | `[%raw]`, `[%mel.raw]` and structure forms |
| promises | `Js.Promise` |
| javascript_api | Js, Node or Dom API references, opens and aliases |
| javascript_extension | JS-only time/debugger/re/obj/external/node PPX extensions |
| javascript_deriving | jsConverter derivation emits JS index/mapper operations |
| javascript_ffi | JS attributes, uncurried calls, property syntax, named JS externals |
| effects | Effect/Thread/Condition APIs, effect syntax, Domain.spawn/join; sequential Domain.DLS and Mutex remain selected |
| marshal | Marshal API or direct serialization runtime primitive |
| unix | Unix API |
| str | Str API |
| react | React, ReasonReact or JSX |
| recursive_modules | Recursive module initialization protocol |
| excluded_stdlib | Explicit unsupported M5 modules or OCaml object runtime |
| excluded_belt | Belt family outside Id/Array/List/Option/Int/Float/Range/SortArray and its Int/String specializations |

Ordinary `%`/`caml_` primitives are not automatically JS externals. Serialization
primitives are excluded explicitly. The suite's named external globals and
`mel.*`/`[@u]` declarations target JavaScript; Python FFI tests belong separately.

From the repository root, regenerate and check using the same toolchain:

```sh
TMPDIR="$HOME/.cache/opam-tmp" opam exec --switch=melange-python -- python3 scripts/classify_melange_tests.py
TMPDIR="$HOME/.cache/opam-tmp" opam exec --switch=melange-python -- python3 scripts/classify_melange_tests.py --check
```

After changing rules, update this audit's final summary and run
`scripts/tests/test_classify_melange_tests.py`; its documentation checks prevent
count drift. Do not edit upstream tests or the JS checksum inventory.

## Reproducible sample

Pre-audit base: `b591ece7c7a8cc3ef17e8c645ea868ecc6a16042` (NAT-826).
For each initial status independently, sort by the hexadecimal SHA-256 of the
UTF-8 repository-relative path (no newline), then take the first 50. No random
seed is needed. This selection is fixed to the pre-audit inventory, not the
post-fix statuses. Run this one-line command from the repository root:

```sh
python3 -c 'import hashlib,subprocess,tomllib; d=tomllib.loads(subprocess.check_output(["git","show","b591ece7c7a8cc3ef17e8c645ea868ecc6a16042:tests/melange-suite/classification.toml"],text=True)); [print(s,e["path"]) for s in ("applicable","skip") for e in sorted((e for e in d["files"] if e["status"]==s),key=lambda e:hashlib.sha256(e["path"].encode()).hexdigest())[:50]]'
```

## Audit findings

The Worker inspected all 100 sampled files against their recorded reasons and
the milestone rules. The tables retain each exact initial reason; unchanged
applicable entries use the same full reason, rather than an abbreviated label.
The 50 initial skips all have valid concrete exclusions. The two dependency
cases were checked in both consumer and dependency sources. No sampled skip
was restored to applicable. Six initial applicable files need exclusions:
Belt.Result, Arg, Complex, CamlinternalOO classes, direct Marshal primitives,
and jsConverter-generated JS operations. No sampled file is a missed support
helper under the documented imported-module/entrypoint definition.

Corrections apply to the entire inventory, not just these samples: selected
Stdlib/Belt scope, implicit object runtime, Marshal runtime symbols and
jsConverter derivations. The old effects rule also rejected any `Domain`,
`Mutex`, or identifier `perform`; it now preserves selected sequential APIs
and ordinary identifiers while excluding actual effects/concurrency.
This last narrowing does not change any pinned entry. Existing JS config,
uncurried syntax and JS external exclusions remain valid for the original
upstream sources. No generic or empty reason was found across the complete
pre-audit skip set; all final skips likewise have category and located evidence.

### 50 initial applicable files

| File | Initial status | Initial reason | Verified finding | Post-fix status |
| --- | --- | --- | --- | --- |
| [compiler/jscomp/test/unitest_string.ml](../../compiler/jscomp/test/unitest_string.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Empty compile fixture | applicable |
| [compiler/jscomp/test/gpr_858_test.ml](../../compiler/jscomp/test/gpr_858_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | List reference declarations; commented regression is inactive | applicable |
| [compiler/jscomp/test/test_while_closure.ml](../../compiler/jscomp/test/test_while_closure.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | While-loop closures, Array.iter and eager assertion | applicable |
| [compiler/jscomp/test/small_inline_test.ml](../../compiler/jscomp/test/small_inline_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Higher-order and recursive function compile fixture | applicable |
| [compiler/jscomp/test/buffer_test.ml](../../compiler/jscomp/test/buffer_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Bytes and Buffer Mt suite | applicable |
| [compiler/jscomp/test/gpr_2642_test.ml](../../compiler/jscomp/test/gpr_2642_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Recursive path variant pattern matching | applicable |
| [compiler/jscomp/test/match_case_test.ml](../../compiler/jscomp/test/match_case_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Escaped-string pattern Mt suite | applicable |
| [compiler/jscomp/test/gpr_1749_test.ml](../../compiler/jscomp/test/gpr_1749_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Float/boolean expression Mt suite | applicable |
| [compiler/jscomp/test/a_scope_bug.ml](../../compiler/jscomp/test/a_scope_bug.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Mutual recursion and shadowed local variables | applicable |
| [compiler/jscomp/test/printf_sim.ml](../../compiler/jscomp/test/printf_sim.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Printf formatting initializers | applicable |
| [compiler/jscomp/test/string_bound_get_test.ml](../../compiler/jscomp/test/string_bound_get_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | String and Bytes bound checks | applicable |
| [compiler/jscomp/test/const_defs_test.ml](../../compiler/jscomp/test/const_defs_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Const_defs helper import and invalid_arg | applicable |
| [compiler/jscomp/test/belt_result_alias_test.ml](../../compiler/jscomp/test/belt_result_alias_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Belt.Result is outside selected M6 aliases | skip |
| [compiler/jscomp/test/test_order_tailcall.ml](../../compiler/jscomp/test/test_order_tailcall.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Tail recursion compile fixture | applicable |
| [compiler/jscomp/test/gpr_1822_test.ml](../../compiler/jscomp/test/gpr_1822_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Ordinary variants and floating arithmetic Mt suite | applicable |
| [compiler/jscomp/test/test_trywith.ml](../../compiler/jscomp/test/test_trywith.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Exception patterns; Undefined_recursive_module is only a constructor | applicable |
| [compiler/jscomp/test/gpr_1762_test.ml](../../compiler/jscomp/test/gpr_1762_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Reference mutation and pipeline Mt suite | applicable |
| [compiler/jscomp/test/if_used_test.ml](../../compiler/jscomp/test/if_used_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Class instance requires excluded CamlinternalOO | skip |
| [compiler/jscomp/test/glob/glob_test_u.ml](../../compiler/jscomp/test/glob/glob_test_u.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Glob_u helper import | applicable |
| [compiler/jscomp/test/glob/xlob_x.ml](../../compiler/jscomp/test/glob/xlob_x.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Unreferenced integer compile fixture | applicable |
| [compiler/jscomp/test/argv_test.ml](../../compiler/jscomp/test/argv_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Arg parser outside selected M5 subset | skip |
| [compiler/jscomp/test/string_constant_compare.ml](../../compiler/jscomp/test/string_constant_compare.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | String literal equality compile fixture | applicable |
| [compiler/jscomp/test/floatarray_test.ml](../../compiler/jscomp/test/floatarray_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Array.Floatarray Mt suite; Array is selected | applicable |
| [compiler/jscomp/test/single_module_alias.ml](../../compiler/jscomp/test/single_module_alias.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | List alias compile fixture | applicable |
| [compiler/jscomp/test/test_runtime_encoding.ml](../../compiler/jscomp/test/test_runtime_encoding.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Arrays, records and numeric representations | applicable |
| [compiler/jscomp/test/gpr_1716_test.ml](../../compiler/jscomp/test/gpr_1716_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Cyclic record values and physical equality | applicable |
| [compiler/jscomp/test/test_pervasive.ml](../../compiler/jscomp/test/test_pervasive.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Local Stdlib extension; selected math prelude | applicable |
| [compiler/jscomp/test/demo_int_map.ml](../../compiler/jscomp/test/demo_int_map.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Map.Make integer benchmark; performance is not an exclusion | applicable |
| [compiler/jscomp/test/int32_test.ml](../../compiler/jscomp/test/int32_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Int32/Format suite with portable Ext_array_test dependency | applicable |
| [compiler/jscomp/test/gpr_4639_test.ml](../../compiler/jscomp/test/gpr_4639_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | List/string pattern compile fixture | applicable |
| [compiler/jscomp/test/complex_test.ml](../../compiler/jscomp/test/complex_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Complex is outside selected M5 subset | skip |
| [compiler/jscomp/test/test_unsupported_primitive.ml](../../compiler/jscomp/test/test_unsupported_primitive.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Direct caml_output_value_to_buffer is Marshal serialization | skip |
| [compiler/jscomp/test/big_polyvar_test.ml](../../compiler/jscomp/test/big_polyvar_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | jsConverter derives JS index access/runtime operations | skip |
| [compiler/jscomp/test/int_switch_test.ml](../../compiler/jscomp/test/int_switch_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Integer and variant switch Mt suite | applicable |
| [compiler/jscomp/test/test_cps.ml](../../compiler/jscomp/test/test_cps.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Continuation closures and eager call | applicable |
| [compiler/jscomp/test/gpr_2700_test.ml](../../compiler/jscomp/test/gpr_2700_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Boolean expression compile fixture | applicable |
| [compiler/jscomp/test/gpr_2608_test.ml](../../compiler/jscomp/test/gpr_2608_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Short-circuit evaluation Mt suite | applicable |
| [compiler/jscomp/test/libqueue_test.ml](../../compiler/jscomp/test/libqueue_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Queue operation assertions | applicable |
| [compiler/jscomp/test/to_string_test.ml](../../compiler/jscomp/test/to_string_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Float/int conversion Mt suite | applicable |
| [compiler/jscomp/test/test_string_switch.ml](../../compiler/jscomp/test/test_string_switch.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Sys.os_type string switch | applicable |
| [compiler/jscomp/test/nested_pattern_match_test.ml](../../compiler/jscomp/test/nested_pattern_match_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Nested list/array/record patterns | applicable |
| [compiler/jscomp/test/stack_comp_test.ml](../../compiler/jscomp/test/stack_comp_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Stack suite using replacement Mt_global harness | applicable |
| [compiler/jscomp/test/hash_test.ml](../../compiler/jscomp/test/hash_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Hashtbl hashing Mt suite | applicable |
| [compiler/jscomp/test/test_include.ml](../../compiler/jscomp/test/test_include.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | List include, Set functor and Test_order helper | applicable |
| [compiler/jscomp/test/test_pack.ml](../../compiler/jscomp/test/test_pack.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Empty active source; examples are commented out | applicable |
| [compiler/jscomp/test/default_export_test.ml](../../compiler/jscomp/test/default_export_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Ordinary shadowed default bindings | applicable |
| [compiler/jscomp/test/stringmatch_test.ml](../../compiler/jscomp/test/stringmatch_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | String matching and eager assertions | applicable |
| [compiler/jscomp/test/test_nested_print.ml](../../compiler/jscomp/test/test_nested_print.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Ordinary shadowed parameters and higher-order function fixture | applicable |
| [compiler/jscomp/test/bdd.ml](../../compiler/jscomp/test/bdd.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Pure array-backed BDD benchmark; Node is a constructor | applicable |
| [compiler/jscomp/test/stdlib_bytes_utf8_test.ml](../../compiler/jscomp/test/stdlib_bytes_utf8_test.ml) | applicable | OCaml test/compile fixture; no authorized M7 exclusion matched | Bytes/Uchar UTF codec assertions; both selected | applicable |

### 50 initial skip files

| File | Initial status | Initial reason | Verified finding | Post-fix status |
| --- | --- | --- | --- | --- |
| [compiler/jscomp/test/test_per.ml](../../compiler/jscomp/test/test_per.ml) | skip | JavaScript external binding: "%bs_ref_field0" (line 226) | Confirmed: JavaScript external binding: "%bs_ref_field0" (line 226) | skip |
| [compiler/jscomp/test/gpr_3492_test.ml](../../compiler/jscomp/test/gpr_3492_test.ml) | skip | raw JavaScript extension: '[%%mel.raw' (line 5) | Confirmed: raw JavaScript extension: '[%%mel.raw' (line 5) | skip |
| [compiler/jscomp/test/flow_parser_reg_test.ml](../../compiler/jscomp/test/flow_parser_reg_test.ml) | skip | raw JavaScript extension: '[%mel.raw' (line 13335) | Confirmed: raw JavaScript extension: '[%mel.raw' (line 13335) | skip |
| [compiler/jscomp/test/gpr_3519_test.ml](../../compiler/jscomp/test/gpr_3519_test.ml) | skip | JavaScript FFI syntax: '[@@mel.obj' (line 3) | Confirmed: JavaScript FFI syntax: '[@@mel.obj' (line 3) | skip |
| [compiler/jscomp/test/gpr_1484.ml](../../compiler/jscomp/test/gpr_1484.ml) | skip | JavaScript FFI syntax: '[@mel.as' (line 3) | Confirmed: JavaScript FFI syntax: '[@mel.as' (line 3) | skip |
| [compiler/jscomp/test/demo_page.ml](../../compiler/jscomp/test/demo_page.ml) | skip | JavaScript FFI syntax: '[@@mel.send' (line 28) | Confirmed: JavaScript FFI syntax: '[@@mel.send' (line 28) | skip |
| [compiler/jscomp/test/bs_poly_set_test.ml](../../compiler/jscomp/test/bs_poly_set_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 38) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 38) | skip |
| [compiler/jscomp/test/custom_error_test.ml](../../compiler/jscomp/test/custom_error_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 5) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 5) | skip |
| [compiler/jscomp/test/gpr_1891_test.ml](../../compiler/jscomp/test/gpr_1891_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 30) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 30) | skip |
| [compiler/jscomp/test/test_unsafe_obj_ffi_ppx.ml](../../compiler/jscomp/test/test_unsafe_obj_ffi_ppx.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 7) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 7) | skip |
| [compiler/jscomp/test/bs_rest_test.ml](../../compiler/jscomp/test/bs_rest_test.ml) | skip | raw JavaScript extension: '[%%mel.raw' (line 1) | Confirmed: raw JavaScript extension: '[%%mel.raw' (line 1) | skip |
| [compiler/jscomp/test/test_case_set.ml](../../compiler/jscomp/test/test_case_set.ml) | skip | JavaScript FFI syntax: '##' (line 5) | Confirmed: JavaScript FFI syntax: '##' (line 5) | skip |
| [compiler/jscomp/test/gpr_1717_test.ml](../../compiler/jscomp/test/gpr_1717_test.ml) | skip | recursive modules unsupported (docs/unsupported.md): 'module rec' (line 3) | Confirmed: recursive modules unsupported (docs/unsupported.md): 'module rec' (line 3) | skip |
| [compiler/jscomp/test/caml_compare_test.ml](../../compiler/jscomp/test/caml_compare_test.ml) | skip | raw JavaScript extension: '[%mel.raw' (line 63) | Confirmed: raw JavaScript extension: '[%mel.raw' (line 63) | skip |
| [compiler/jscomp/test/unboxed_crash.ml](../../compiler/jscomp/test/unboxed_crash.ml) | skip | JavaScript FFI syntax: '[@@@mel.config' (line 1) | Confirmed: JavaScript FFI syntax: '[@@@mel.config' (line 1) | skip |
| [compiler/jscomp/test/bs_mutable_set_test.ml](../../compiler/jscomp/test/bs_mutable_set_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 26) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 26) | skip |
| [compiler/jscomp/test/obj_magic_test.ml](../../compiler/jscomp/test/obj_magic_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 3) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 3) | skip |
| [compiler/jscomp/test/unboxed_use_case.ml](../../compiler/jscomp/test/unboxed_use_case.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 23) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 23) | skip |
| [compiler/jscomp/test/test_scope.ml](../../compiler/jscomp/test/test_scope.ml) | skip | JavaScript external binding: "x" (line 3) | Confirmed: JavaScript external binding: "x" (line 3) | skip |
| [compiler/jscomp/test/config2_test.ml](../../compiler/jscomp/test/config2_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 16) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 16) | skip |
| [compiler/jscomp/test/string_get_set_test.ml](../../compiler/jscomp/test/string_get_set_test.ml) | skip | JavaScript FFI syntax: '[@@@mel.config' (line 1) | Confirmed: JavaScript FFI syntax: '[@@@mel.config' (line 1) | skip |
| [compiler/jscomp/test/bs_rbset_int_bench.ml](../../compiler/jscomp/test/bs_rbset_int_bench.ml) | skip | JavaScript-only PPX extension: '[%time' (line 7) | Confirmed: JavaScript-only PPX extension: '[%time' (line 7) | skip |
| [compiler/jscomp/test/rec_module_test.ml](../../compiler/jscomp/test/rec_module_test.ml) | skip | recursive modules unsupported (docs/unsupported.md): 'module rec' (line 1) | Confirmed: recursive modules unsupported (docs/unsupported.md): 'module rec' (line 1) | skip |
| [compiler/jscomp/test/ocaml_parsetree_test.ml](../../compiler/jscomp/test/ocaml_parsetree_test.ml) | skip | JavaScript promise API: 'Js.Promise' (line 2680) | Confirmed: JavaScript promise API: 'Js.Promise' (line 2680) | skip |
| [compiler/jscomp/test/gpr_4491_test.ml](../../compiler/jscomp/test/gpr_4491_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 4) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 4) | skip |
| [compiler/jscomp/test/js_int_test.ml](../../compiler/jscomp/test/js_int_test.ml) | skip | JavaScript/DOM/Node API: 'open Js' (line 1) | Confirmed: JavaScript/DOM/Node API: 'open Js' (line 1) | skip |
| [compiler/jscomp/test/gpr_1728_test.ml](../../compiler/jscomp/test/gpr_1728_test.ml) | skip | JavaScript-only PPX extension: '[%obj' (line 17) | Confirmed: JavaScript-only PPX extension: '[%obj' (line 17) | skip |
| [compiler/jscomp/test/exception_value_test.ml](../../compiler/jscomp/test/exception_value_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 31) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 31) | skip |
| [compiler/jscomp/test/fun_pattern_match.ml](../../compiler/jscomp/test/fun_pattern_match.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 56) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 56) | skip |
| [compiler/jscomp/test/inline_map2_test.ml](../../compiler/jscomp/test/inline_map2_test.ml) | skip | JavaScript external binding: "console.log" (line 356) | Confirmed: JavaScript external binding: "console.log" (line 356) | skip |
| [compiler/jscomp/test/js_formdata_test.ml](../../compiler/jscomp/test/js_formdata_test.ml) | skip | JavaScript promise API: 'Js.Promise' (line 44) | Confirmed: JavaScript promise API: 'Js.Promise' (line 44) | skip |
| [compiler/jscomp/test/unsafe_this.ml](../../compiler/jscomp/test/unsafe_this.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 7) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 7) | skip |
| [compiler/jscomp/test/es6_tests/es6_import.ml](../../compiler/jscomp/test/es6_tests/es6_import.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 1) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 1) | skip |
| [compiler/jscomp/test/map_find_test.ml](../../compiler/jscomp/test/map_find_test.ml) | skip | JavaScript external binding: "console.log" (line 17) | Confirmed: JavaScript external binding: "console.log" (line 17) | skip |
| [compiler/jscomp/test/earger_curry_test.ml](../../compiler/jscomp/test/earger_curry_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 94) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 94) | skip |
| [compiler/jscomp/test/format_test.ml](../../compiler/jscomp/test/format_test.ml) | skip | JavaScript FFI syntax: '[@@mel.scope' (line 22) | Confirmed: JavaScript FFI syntax: '[@@mel.scope' (line 22) | skip |
| [compiler/jscomp/test/parser_api_test.ml](../../compiler/jscomp/test/parser_api_test.ml) | skip | dependency compiler/jscomp/test/parser_api.ml: JavaScript FFI syntax: '[@@@mel.config' (line 1) | Confirmed: dependency compiler/jscomp/test/parser_api.ml: JavaScript FFI syntax: '[@@@mel.config' (line 1); consumer imports dependency and dependency evidence was inspected | skip |
| [compiler/jscomp/test/polyvar_test.ml](../../compiler/jscomp/test/polyvar_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 15) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 15) | skip |
| [compiler/jscomp/test/caml_compare_bigint_test.ml](../../compiler/jscomp/test/caml_compare_bigint_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 46) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 46) | skip |
| [compiler/jscomp/test/js_promise_basic_test.ml](../../compiler/jscomp/test/js_promise_basic_test.ml) | skip | JavaScript promise API: 'Js.Promise' (line 10) | Confirmed: JavaScript promise API: 'Js.Promise' (line 10) | skip |
| [compiler/jscomp/test/bs_list_test.ml](../../compiler/jscomp/test/bs_list_test.ml) | skip | JavaScript/DOM/Node API: 'module J = Js' (line 11) | Confirmed: JavaScript/DOM/Node API: 'module J = Js' (line 11) | skip |
| [compiler/jscomp/test/ffi_js_test.ml](../../compiler/jscomp/test/ffi_js_test.ml) | skip | raw JavaScript extension: '[%mel.raw' (line 1) | Confirmed: raw JavaScript extension: '[%mel.raw' (line 1) | skip |
| [compiler/jscomp/test/pipe_send_readline.ml](../../compiler/jscomp/test/pipe_send_readline.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 15) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 15) | skip |
| [compiler/jscomp/test/class_type_ffi_test.ml](../../compiler/jscomp/test/class_type_ffi_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 4) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 4) | skip |
| [compiler/jscomp/test/gpr_2652_test.ml](../../compiler/jscomp/test/gpr_2652_test.ml) | skip | JavaScript/DOM/Node API: 'Node.' (line 2) | Confirmed: JavaScript/DOM/Node API: 'Node.' (line 2) | skip |
| [compiler/jscomp/test/gpr_3566_drive_test.ml](../../compiler/jscomp/test/gpr_3566_drive_test.ml) | skip | dependency compiler/jscomp/test/gpr_3566_test.ml: JavaScript/DOM/Node API: 'Js.' (line 11) | Confirmed: dependency compiler/jscomp/test/gpr_3566_test.ml: JavaScript/DOM/Node API: 'Js.' (line 11); consumer imports dependency and dependency evidence was inspected | skip |
| [compiler/jscomp/test/ppx_apply_test.ml](../../compiler/jscomp/test/ppx_apply_test.ml) | skip | JavaScript FFI syntax: '[@u' (line 9) | Confirmed: JavaScript FFI syntax: '[@u' (line 9) | skip |
| [compiler/jscomp/test/js_map_test.ml](../../compiler/jscomp/test/js_map_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 4) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 4) | skip |
| [compiler/jscomp/test/gpr_2352_test.ml](../../compiler/jscomp/test/gpr_2352_test.ml) | skip | JavaScript FFI syntax: '##' (line 4) | Confirmed: JavaScript FFI syntax: '##' (line 4) | skip |
| [compiler/jscomp/test/gpr_1658_test.ml](../../compiler/jscomp/test/gpr_1658_test.ml) | skip | JavaScript/DOM/Node API: 'Js.' (line 11) | Confirmed: JavaScript/DOM/Node API: 'Js.' (line 11) | skip |

## Inventory counts

Before: total 677, test_total 625, applicable 303, skip 322, support 52.
Before skip reasons: javascript_api 184, javascript_extension 19,
javascript_ffi 72, promises 5, raw_javascript 36, react 1,
recursive_modules 5. The final generated summary is reproduced verbatim below;
status and reason totals are checked by pytest.

```toml
[summary]
total = 677
test_total = 625
applicable = 264
skip = 361
support = 52

[summary.skip_by_reason]
excluded_belt = 5
excluded_stdlib = 32
javascript_api = 184
javascript_deriving = 5
javascript_extension = 19
javascript_ffi = 68
marshal = 1
promises = 5
raw_javascript = 36
react = 1
recursive_modules = 5
```
