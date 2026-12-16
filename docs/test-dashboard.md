<!-- SPDX-License-Identifier: MIT -->
# Melange suite test dashboard

applicable=261 pass=239 (91.57%) fail=22 skip=364

| Metric | Count |
| --- | ---: |
| Applicable | 261 |
| Pass | 239 |
| Pass rate | 91.57% |
| Fail | 22 |
| Compile error | 10 |
| Execution error | 9 |
| **Timeout** | 3 |
| Skip | 364 |
| Test total (applicable + skip) | 625 |
| Support (excluded from test totals) | 52 |

Pass rate is pass / applicable × 100. Skips and support files are excluded from that denominator.

## Failures grouped by first_error

### `Error: melange-python: unsupported construct Lletrec non-function binding` (5)

- [compiler/jscomp/test/a_recursive_type.ml](../compiler/jscomp/test/a_recursive_type.ml) — compile_error / compile
- [compiler/jscomp/test/flattern_order_test.ml](../compiler/jscomp/test/flattern_order_test.ml) — compile_error / compile
- [compiler/jscomp/test/gpr_1716_test.ml](../compiler/jscomp/test/gpr_1716_test.ml) — compile_error / compile
- [compiler/jscomp/test/rec_fun_test.ml](../compiler/jscomp/test/rec_fun_test.ml) — compile_error / compile
- [compiler/jscomp/test/recursive_records_test.ml](../compiler/jscomp/test/recursive_records_test.ml) — compile_error / compile

### `execute exceeded 30s timeout` (3)

- [compiler/jscomp/test/bdd.ml](../compiler/jscomp/test/bdd.ml) — **TIMEOUT** / execute
- [compiler/jscomp/test/demo_int_map.ml](../compiler/jscomp/test/demo_int_map.ml) — **TIMEOUT** / execute
- [compiler/jscomp/test/stdlib_bytes_utf8_test.ml](../compiler/jscomp/test/stdlib_bytes_utf8_test.ml) — **TIMEOUT** / execute

### `melc: internal error, uncaught exception: File "./lam_convert.cppo.ml", line 314, characters 19-25: Assertion failed` (2)

- [compiler/jscomp/test/test_pervasive.ml](../compiler/jscomp/test/test_pervasive.ml) — compile_error / compile
- [compiler/jscomp/test/test_primitive.ml](../compiler/jscomp/test/test_primitive.ml) — compile_error / compile

### `Error: melange-python: unsupported Pccall primitive caml_int64_min` (1)

- [compiler/jscomp/test/bs_min_max_test.ml](../compiler/jscomp/test/bs_min_max_test.ml) — compile_error / compile

### `Error: melange-python: unsupported construct Lsend` (1)

- [compiler/jscomp/test/test_obj.ml](../compiler/jscomp/test/test_obj.ml) — compile_error / compile

### `Error: melange-python: unsupported construct duprecord` (1)

- [compiler/jscomp/test/large_record_duplication_test.ml](../compiler/jscomp/test/large_record_duplication_test.ml) — compile_error / compile

### `FAIL File "406_primitive_test.ml", line 24, characters 6-13 id 2: {'TAG': 0, '_0': 'Python'} vs {'_0': 'Melange', 'TAG': 0}` (1)

- [compiler/jscomp/test/406_primitive_test.ml](../compiler/jscomp/test/406_primitive_test.ml) — execution_error / execute

### `FAIL File "hash_collision_test.ml", line 27, characters 9-16 id 3: 1 vs 0` (1)

- [compiler/jscomp/test/hash_collision_test.ml](../compiler/jscomp/test/hash_collision_test.ml) — execution_error / execute

### `FAIL File "random_test.ml", line 26, characters 5-12 id 2: [False, True, False, True, False, True, ...] vs [True, True, True, True, True, False, ...]` (1)

- [compiler/jscomp/test/random_test.ml](../compiler/jscomp/test/random_test.ml) — execution_error / execute

### `FAIL iteration: 10000 vs -1` (1)

- [compiler/jscomp/test/map_test.ml](../compiler/jscomp/test/map_test.ml) — execution_error / execute

### `Fatal error: exception File "gpr_2474.ml", line 6, characters 4-9: Pattern matching failed` (1)

- [compiler/jscomp/test/gpr_2474.ml](../compiler/jscomp/test/gpr_2474.ml) — execution_error / execute

### `Fatal error: exception Not_found` (1)

- [compiler/jscomp/test/list_stack.ml](../compiler/jscomp/test/list_stack.ml) — execution_error / execute

### `Fatal error: exception Stack overflow` (1)

- [compiler/jscomp/test/qcc.ml](../compiler/jscomp/test/qcc.ml) — execution_error / execute

### `ModuleNotFoundError: No module named 'U'` (1)

- [compiler/jscomp/test/test_ari.ml](../compiler/jscomp/test/test_ari.ml) — execution_error / execute

### `SyntaxError: too many nested parentheses` (1)

- [compiler/jscomp/test/int64_string_test.ml](../compiler/jscomp/test/int64_string_test.ml) — execution_error / execute

## Skips grouped by reason category

### javascript_api (184)

- [compiler/jscomp/test/acyc/a4_a5.ml](../compiler/jscomp/test/acyc/a4_a5.ml)
- [compiler/jscomp/test/acyc/x.ml](../compiler/jscomp/test/acyc/x.ml)
- [compiler/jscomp/test/app_root_finder.ml](../compiler/jscomp/test/app_root_finder.ml)
- [compiler/jscomp/test/array_subtle_test.ml](../compiler/jscomp/test/array_subtle_test.ml)
- [compiler/jscomp/test/attr_test.ml](../compiler/jscomp/test/attr_test.ml)
- [compiler/jscomp/test/bs_MapInt_test.ml](../compiler/jscomp/test/bs_MapInt_test.ml)
- [compiler/jscomp/test/bs_abstract_test.ml](../compiler/jscomp/test/bs_abstract_test.ml)
- [compiler/jscomp/test/bs_array_test.ml](../compiler/jscomp/test/bs_array_test.ml)
- [compiler/jscomp/test/bs_auto_uncurry.ml](../compiler/jscomp/test/bs_auto_uncurry.ml)
- [compiler/jscomp/test/bs_list_test.ml](../compiler/jscomp/test/bs_list_test.ml)
- [compiler/jscomp/test/bs_map_set_dict_test.ml](../compiler/jscomp/test/bs_map_set_dict_test.ml)
- [compiler/jscomp/test/bs_mutable_set_test.ml](../compiler/jscomp/test/bs_mutable_set_test.ml)
- [compiler/jscomp/test/bs_poly_map_test.ml](../compiler/jscomp/test/bs_poly_map_test.ml)
- [compiler/jscomp/test/bs_poly_mutable_set_test.ml](../compiler/jscomp/test/bs_poly_mutable_set_test.ml)
- [compiler/jscomp/test/bs_poly_set_test.ml](../compiler/jscomp/test/bs_poly_set_test.ml)
- [compiler/jscomp/test/bs_qualified.ml](../compiler/jscomp/test/bs_qualified.ml)
- [compiler/jscomp/test/bs_queue_test.ml](../compiler/jscomp/test/bs_queue_test.ml)
- [compiler/jscomp/test/bs_set_int_test.ml](../compiler/jscomp/test/bs_set_int_test.ml)
- [compiler/jscomp/test/bs_splice_partial.ml](../compiler/jscomp/test/bs_splice_partial.ml)
- [compiler/jscomp/test/bs_stack_test.ml](../compiler/jscomp/test/bs_stack_test.ml)
- [compiler/jscomp/test/bs_string_test.ml](../compiler/jscomp/test/bs_string_test.ml)
- [compiler/jscomp/test/bs_unwrap_test.ml](../compiler/jscomp/test/bs_unwrap_test.ml)
- [compiler/jscomp/test/bytes_split_gpr_743_test.ml](../compiler/jscomp/test/bytes_split_gpr_743_test.ml)
- [compiler/jscomp/test/caml_compare_bigint_test.ml](../compiler/jscomp/test/caml_compare_bigint_test.ml)
- [compiler/jscomp/test/caml_sys_poly_fill_test.ml](../compiler/jscomp/test/caml_sys_poly_fill_test.ml)
- [compiler/jscomp/test/chn_test.ml](../compiler/jscomp/test/chn_test.ml)
- [compiler/jscomp/test/class3_test.ml](../compiler/jscomp/test/class3_test.ml)
- [compiler/jscomp/test/class_repr.ml](../compiler/jscomp/test/class_repr.ml)
- [compiler/jscomp/test/class_setter_getter.ml](../compiler/jscomp/test/class_setter_getter.ml)
- [compiler/jscomp/test/class_type_ffi_test.ml](../compiler/jscomp/test/class_type_ffi_test.ml)
- [compiler/jscomp/test/coercion_module_alias_test.ml](../compiler/jscomp/test/coercion_module_alias_test.ml)
- [compiler/jscomp/test/config2_test.ml](../compiler/jscomp/test/config2_test.ml)
- [compiler/jscomp/test/custom_error_test.ml](../compiler/jscomp/test/custom_error_test.ml)
- [compiler/jscomp/test/debugger_test.ml](../compiler/jscomp/test/debugger_test.ml)
- [compiler/jscomp/test/defunctor_make_test.ml](../compiler/jscomp/test/defunctor_make_test.ml)
- [compiler/jscomp/test/demo.ml](../compiler/jscomp/test/demo.ml)
- [compiler/jscomp/test/demo_pipe.ml](../compiler/jscomp/test/demo_pipe.ml)
- [compiler/jscomp/test/earger_curry_test.ml](../compiler/jscomp/test/earger_curry_test.ml)
- [compiler/jscomp/test/effect.ml](../compiler/jscomp/test/effect.ml)
- [compiler/jscomp/test/equal_box_test.ml](../compiler/jscomp/test/equal_box_test.ml)
- [compiler/jscomp/test/es6_tests/es6_import.ml](../compiler/jscomp/test/es6_tests/es6_import.ml)
- [compiler/jscomp/test/esmodule_ref.ml](../compiler/jscomp/test/esmodule_ref.ml)
- [compiler/jscomp/test/event_ffi.ml](../compiler/jscomp/test/event_ffi.ml)
- [compiler/jscomp/test/exception_rebound_err_test.ml](../compiler/jscomp/test/exception_rebound_err_test.ml)
- [compiler/jscomp/test/exception_repr_test.ml](../compiler/jscomp/test/exception_repr_test.ml)
- [compiler/jscomp/test/exception_value_test.ml](../compiler/jscomp/test/exception_value_test.ml)
- [compiler/jscomp/test/exn_error_pattern.ml](../compiler/jscomp/test/exn_error_pattern.ml)
- [compiler/jscomp/test/external_intf_impl.ml](../compiler/jscomp/test/external_intf_impl.ml)
- [compiler/jscomp/test/ffi_array_test.ml](../compiler/jscomp/test/ffi_array_test.ml)
- [compiler/jscomp/test/ffi_test.ml](../compiler/jscomp/test/ffi_test.ml)
- [compiler/jscomp/test/float_test.ml](../compiler/jscomp/test/float_test.ml)
- [compiler/jscomp/test/fs_test.ml](../compiler/jscomp/test/fs_test.ml)
- [compiler/jscomp/test/fun_pattern_match.ml](../compiler/jscomp/test/fun_pattern_match.ml)
- [compiler/jscomp/test/functor_app_test.ml](../compiler/jscomp/test/functor_app_test.ml)
- [compiler/jscomp/test/functor_ffi.ml](../compiler/jscomp/test/functor_ffi.ml)
- [compiler/jscomp/test/google_closure_test.ml](../compiler/jscomp/test/google_closure_test.ml)
- [compiler/jscomp/test/gpr_1072.ml](../compiler/jscomp/test/gpr_1072.ml)
- [compiler/jscomp/test/gpr_1245_test.ml](../compiler/jscomp/test/gpr_1245_test.ml)
- [compiler/jscomp/test/gpr_1268.ml](../compiler/jscomp/test/gpr_1268.ml)
- [compiler/jscomp/test/gpr_1409_test.ml](../compiler/jscomp/test/gpr_1409_test.ml)
- [compiler/jscomp/test/gpr_1423_app_test.ml](../compiler/jscomp/test/gpr_1423_app_test.ml)
- [compiler/jscomp/test/gpr_1481.ml](../compiler/jscomp/test/gpr_1481.ml)
- [compiler/jscomp/test/gpr_1501_test.ml](../compiler/jscomp/test/gpr_1501_test.ml)
- [compiler/jscomp/test/gpr_1600_test.ml](../compiler/jscomp/test/gpr_1600_test.ml)
- [compiler/jscomp/test/gpr_1658_test.ml](../compiler/jscomp/test/gpr_1658_test.ml)
- [compiler/jscomp/test/gpr_1698_test.ml](../compiler/jscomp/test/gpr_1698_test.ml)
- [compiler/jscomp/test/gpr_1817_test.ml](../compiler/jscomp/test/gpr_1817_test.ml)
- [compiler/jscomp/test/gpr_1891_test.ml](../compiler/jscomp/test/gpr_1891_test.ml)
- [compiler/jscomp/test/gpr_1946_test.ml](../compiler/jscomp/test/gpr_1946_test.ml)
- [compiler/jscomp/test/gpr_2316_test.ml](../compiler/jscomp/test/gpr_2316_test.ml)
- [compiler/jscomp/test/gpr_2503_test.ml](../compiler/jscomp/test/gpr_2503_test.ml)
- [compiler/jscomp/test/gpr_2652_test.ml](../compiler/jscomp/test/gpr_2652_test.ml)
- [compiler/jscomp/test/gpr_3154_test.ml](../compiler/jscomp/test/gpr_3154_test.ml)
- [compiler/jscomp/test/gpr_3548_test.ml](../compiler/jscomp/test/gpr_3548_test.ml)
- [compiler/jscomp/test/gpr_3566_drive_test.ml](../compiler/jscomp/test/gpr_3566_drive_test.ml)
- [compiler/jscomp/test/gpr_3852_alias.ml](../compiler/jscomp/test/gpr_3852_alias.ml)
- [compiler/jscomp/test/gpr_3852_alias_reify.ml](../compiler/jscomp/test/gpr_3852_alias_reify.ml)
- [compiler/jscomp/test/gpr_3852_effect.ml](../compiler/jscomp/test/gpr_3852_effect.ml)
- [compiler/jscomp/test/gpr_3895_test.ml](../compiler/jscomp/test/gpr_3895_test.ml)
- [compiler/jscomp/test/gpr_4025_test.ml](../compiler/jscomp/test/gpr_4025_test.ml)
- [compiler/jscomp/test/gpr_4069_test.ml](../compiler/jscomp/test/gpr_4069_test.ml)
- [compiler/jscomp/test/gpr_4274_test.ml](../compiler/jscomp/test/gpr_4274_test.ml)
- [compiler/jscomp/test/gpr_4280_test.ml](../compiler/jscomp/test/gpr_4280_test.ml)
- [compiler/jscomp/test/gpr_4491_test.ml](../compiler/jscomp/test/gpr_4491_test.ml)
- [compiler/jscomp/test/gpr_658.ml](../compiler/jscomp/test/gpr_658.ml)
- [compiler/jscomp/test/gpr_974_test.ml](../compiler/jscomp/test/gpr_974_test.ml)
- [compiler/jscomp/test/gpr_977_test.ml](../compiler/jscomp/test/gpr_977_test.ml)
- [compiler/jscomp/test/hello.foo.ml](../compiler/jscomp/test/hello.foo.ml)
- [compiler/jscomp/test/ignore_test.ml](../compiler/jscomp/test/ignore_test.ml)
- [compiler/jscomp/test/imm_map_bench.ml](../compiler/jscomp/test/imm_map_bench.ml)
- [compiler/jscomp/test/incomplete_toplevel_test.ml](../compiler/jscomp/test/incomplete_toplevel_test.ml)
- [compiler/jscomp/test/infer_type_test.ml](../compiler/jscomp/test/infer_type_test.ml)
- [compiler/jscomp/test/inline_const.ml](../compiler/jscomp/test/inline_const.ml)
- [compiler/jscomp/test/inline_const_test.ml](../compiler/jscomp/test/inline_const_test.ml)
- [compiler/jscomp/test/inline_record_test.ml](../compiler/jscomp/test/inline_record_test.ml)
- [compiler/jscomp/test/inline_string_test.ml](../compiler/jscomp/test/inline_string_test.ml)
- [compiler/jscomp/test/inner_call.ml](../compiler/jscomp/test/inner_call.ml)
- [compiler/jscomp/test/inner_unused.ml](../compiler/jscomp/test/inner_unused.ml)
- [compiler/jscomp/test/int64_string_bench.ml](../compiler/jscomp/test/int64_string_bench.ml)
- [compiler/jscomp/test/int_overflow_test.ml](../compiler/jscomp/test/int_overflow_test.ml)
- [compiler/jscomp/test/internal_unused_test.ml](../compiler/jscomp/test/internal_unused_test.ml)
- [compiler/jscomp/test/io_test.ml](../compiler/jscomp/test/io_test.ml)
- [compiler/jscomp/test/js_array_test.ml](../compiler/jscomp/test/js_array_test.ml)
- [compiler/jscomp/test/js_date_test.ml](../compiler/jscomp/test/js_date_test.ml)
- [compiler/jscomp/test/js_dict_test.ml](../compiler/jscomp/test/js_dict_test.ml)
- [compiler/jscomp/test/js_exception_catch_test.ml](../compiler/jscomp/test/js_exception_catch_test.ml)
- [compiler/jscomp/test/js_file_test.ml](../compiler/jscomp/test/js_file_test.ml)
- [compiler/jscomp/test/js_float_test.ml](../compiler/jscomp/test/js_float_test.ml)
- [compiler/jscomp/test/js_global_test.ml](../compiler/jscomp/test/js_global_test.ml)
- [compiler/jscomp/test/js_int_test.ml](../compiler/jscomp/test/js_int_test.ml)
- [compiler/jscomp/test/js_json_test.ml](../compiler/jscomp/test/js_json_test.ml)
- [compiler/jscomp/test/js_map_test.ml](../compiler/jscomp/test/js_map_test.ml)
- [compiler/jscomp/test/js_math_test.ml](../compiler/jscomp/test/js_math_test.ml)
- [compiler/jscomp/test/js_null_test.ml](../compiler/jscomp/test/js_null_test.ml)
- [compiler/jscomp/test/js_null_undefined_test.ml](../compiler/jscomp/test/js_null_undefined_test.ml)
- [compiler/jscomp/test/js_obj_test.ml](../compiler/jscomp/test/js_obj_test.ml)
- [compiler/jscomp/test/js_re_test.ml](../compiler/jscomp/test/js_re_test.ml)
- [compiler/jscomp/test/js_set_test.ml](../compiler/jscomp/test/js_set_test.ml)
- [compiler/jscomp/test/js_string_test.ml](../compiler/jscomp/test/js_string_test.ml)
- [compiler/jscomp/test/js_typed_array_test.ml](../compiler/jscomp/test/js_typed_array_test.ml)
- [compiler/jscomp/test/js_undefined_test.ml](../compiler/jscomp/test/js_undefined_test.ml)
- [compiler/jscomp/test/js_weakmap_test.ml](../compiler/jscomp/test/js_weakmap_test.ml)
- [compiler/jscomp/test/js_weakset_test.ml](../compiler/jscomp/test/js_weakset_test.ml)
- [compiler/jscomp/test/key_word_property_plus_test.ml](../compiler/jscomp/test/key_word_property_plus_test.ml)
- [compiler/jscomp/test/label_uncurry.ml](../compiler/jscomp/test/label_uncurry.ml)
- [compiler/jscomp/test/lib_js_test.ml](../compiler/jscomp/test/lib_js_test.ml)
- [compiler/jscomp/test/local_class_type.ml](../compiler/jscomp/test/local_class_type.ml)
- [compiler/jscomp/test/mario_game.ml](../compiler/jscomp/test/mario_game.ml)
- [compiler/jscomp/test/mel_267_test.ml](../compiler/jscomp/test/mel_267_test.ml)
- [compiler/jscomp/test/mock_mt.ml](../compiler/jscomp/test/mock_mt.ml)
- [compiler/jscomp/test/module_alias_test.ml](../compiler/jscomp/test/module_alias_test.ml)
- [compiler/jscomp/test/module_as_function.ml](../compiler/jscomp/test/module_as_function.ml)
- [compiler/jscomp/test/module_splice_test.ml](../compiler/jscomp/test/module_splice_test.ml)
- [compiler/jscomp/test/more_poly_variant_test.ml](../compiler/jscomp/test/more_poly_variant_test.ml)
- [compiler/jscomp/test/mutable_obj_test.ml](../compiler/jscomp/test/mutable_obj_test.ml)
- [compiler/jscomp/test/nested_obj_test.ml](../compiler/jscomp/test/nested_obj_test.ml)
- [compiler/jscomp/test/node_fs_test.ml](../compiler/jscomp/test/node_fs_test.ml)
- [compiler/jscomp/test/node_path_test.ml](../compiler/jscomp/test/node_path_test.ml)
- [compiler/jscomp/test/obj_literal_ppx_test.ml](../compiler/jscomp/test/obj_literal_ppx_test.ml)
- [compiler/jscomp/test/obj_magic_test.ml](../compiler/jscomp/test/obj_magic_test.ml)
- [compiler/jscomp/test/obj_type_test.ml](../compiler/jscomp/test/obj_type_test.ml)
- [compiler/jscomp/test/ocaml_414_upgrade_test.ml](../compiler/jscomp/test/ocaml_414_upgrade_test.ml)
- [compiler/jscomp/test/oo_js_test_date.ml](../compiler/jscomp/test/oo_js_test_date.ml)
- [compiler/jscomp/test/option_repr_test.ml](../compiler/jscomp/test/option_repr_test.ml)
- [compiler/jscomp/test/optional_regression_test.ml](../compiler/jscomp/test/optional_regression_test.ml)
- [compiler/jscomp/test/pipe_send_readline.ml](../compiler/jscomp/test/pipe_send_readline.ml)
- [compiler/jscomp/test/poly_type.ml](../compiler/jscomp/test/poly_type.ml)
- [compiler/jscomp/test/polyvar_test.ml](../compiler/jscomp/test/polyvar_test.ml)
- [compiler/jscomp/test/ppx_this_obj_field.ml](../compiler/jscomp/test/ppx_this_obj_field.ml)
- [compiler/jscomp/test/prepend_data_ffi.ml](../compiler/jscomp/test/prepend_data_ffi.ml)
- [compiler/jscomp/test/print_alpha_test.ml](../compiler/jscomp/test/print_alpha_test.ml)
- [compiler/jscomp/test/promise_catch_test.ml](../compiler/jscomp/test/promise_catch_test.ml)
- [compiler/jscomp/test/rec_value_test.ml](../compiler/jscomp/test/rec_value_test.ml)
- [compiler/jscomp/test/record_debug_test.ml](../compiler/jscomp/test/record_debug_test.ml)
- [compiler/jscomp/test/record_name_test.ml](../compiler/jscomp/test/record_name_test.ml)
- [compiler/jscomp/test/return_check.ml](../compiler/jscomp/test/return_check.ml)
- [compiler/jscomp/test/sexpm_test.ml](../compiler/jscomp/test/sexpm_test.ml)
- [compiler/jscomp/test/side_effect.ml](../compiler/jscomp/test/side_effect.ml)
- [compiler/jscomp/test/submodule.ml](../compiler/jscomp/test/submodule.ml)
- [compiler/jscomp/test/submodule_call.ml](../compiler/jscomp/test/submodule_call.ml)
- [compiler/jscomp/test/test_bs_this.ml](../compiler/jscomp/test/test_bs_this.ml)
- [compiler/jscomp/test/test_case_opt_collision.ml](../compiler/jscomp/test/test_case_opt_collision.ml)
- [compiler/jscomp/test/test_google_closure.ml](../compiler/jscomp/test/test_google_closure.ml)
- [compiler/jscomp/test/test_http_server.ml](../compiler/jscomp/test/test_http_server.ml)
- [compiler/jscomp/test/test_index.ml](../compiler/jscomp/test/test_index.ml)
- [compiler/jscomp/test/test_obj_simple_ffi.ml](../compiler/jscomp/test/test_obj_simple_ffi.ml)
- [compiler/jscomp/test/test_promise_bind.ml](../compiler/jscomp/test/test_promise_bind.ml)
- [compiler/jscomp/test/test_react.ml](../compiler/jscomp/test/test_react.ml)
- [compiler/jscomp/test/test_require.ml](../compiler/jscomp/test/test_require.ml)
- [compiler/jscomp/test/test_string_const.ml](../compiler/jscomp/test/test_string_const.ml)
- [compiler/jscomp/test/test_unsafe_cmp.ml](../compiler/jscomp/test/test_unsafe_cmp.ml)
- [compiler/jscomp/test/test_unsafe_obj_ffi_ppx.ml](../compiler/jscomp/test/test_unsafe_obj_ffi_ppx.ml)
- [compiler/jscomp/test/typeof_test.ml](../compiler/jscomp/test/typeof_test.ml)
- [compiler/jscomp/test/unboxed_use_case.ml](../compiler/jscomp/test/unboxed_use_case.ml)
- [compiler/jscomp/test/uncurry_method.ml](../compiler/jscomp/test/uncurry_method.ml)
- [compiler/jscomp/test/uncurry_test.ml](../compiler/jscomp/test/uncurry_test.ml)
- [compiler/jscomp/test/undef_regression2_test.ml](../compiler/jscomp/test/undef_regression2_test.ml)
- [compiler/jscomp/test/undef_regression_test.ml](../compiler/jscomp/test/undef_regression_test.ml)
- [compiler/jscomp/test/unit_undefined_test.ml](../compiler/jscomp/test/unit_undefined_test.ml)
- [compiler/jscomp/test/unsafe_obj_external.ml](../compiler/jscomp/test/unsafe_obj_external.ml)
- [compiler/jscomp/test/unsafe_this.ml](../compiler/jscomp/test/unsafe_this.ml)
- [compiler/jscomp/test/update_record_test.ml](../compiler/jscomp/test/update_record_test.ml)
- [compiler/jscomp/test/watch_test.ml](../compiler/jscomp/test/watch_test.ml)
- [compiler/jscomp/test/webpack_config.ml](../compiler/jscomp/test/webpack_config.ml)

### javascript_ffi (64)

- [compiler/jscomp/test/arity_deopt_test.ml](../compiler/jscomp/test/arity_deopt_test.ml)
- [compiler/jscomp/test/arity_ml.ml](../compiler/jscomp/test/arity_ml.ml)
- [compiler/jscomp/test/bang_primitive.ml](../compiler/jscomp/test/bang_primitive.ml)
- [compiler/jscomp/test/bench.ml](../compiler/jscomp/test/bench.ml)
- [compiler/jscomp/test/class_test.ml](../compiler/jscomp/test/class_test.ml)
- [compiler/jscomp/test/config1_test.ml](../compiler/jscomp/test/config1_test.ml)
- [compiler/jscomp/test/console_log_test.ml](../compiler/jscomp/test/console_log_test.ml)
- [compiler/jscomp/test/debug_tmp.ml](../compiler/jscomp/test/debug_tmp.ml)
- [compiler/jscomp/test/demo_page.ml](../compiler/jscomp/test/demo_page.ml)
- [compiler/jscomp/test/derive_projector_test.ml](../compiler/jscomp/test/derive_projector_test.ml)
- [compiler/jscomp/test/external_ppx.ml](../compiler/jscomp/test/external_ppx.ml)
- [compiler/jscomp/test/format_test.ml](../compiler/jscomp/test/format_test.ml)
- [compiler/jscomp/test/gpr_1063_test.ml](../compiler/jscomp/test/gpr_1063_test.ml)
- [compiler/jscomp/test/gpr_1072_reg.ml](../compiler/jscomp/test/gpr_1072_reg.ml)
- [compiler/jscomp/test/gpr_1170.ml](../compiler/jscomp/test/gpr_1170.ml)
- [compiler/jscomp/test/gpr_1484.ml](../compiler/jscomp/test/gpr_1484.ml)
- [compiler/jscomp/test/gpr_2352_test.ml](../compiler/jscomp/test/gpr_2352_test.ml)
- [compiler/jscomp/test/gpr_2614_test.ml](../compiler/jscomp/test/gpr_2614_test.ml)
- [compiler/jscomp/test/gpr_2633_test.ml](../compiler/jscomp/test/gpr_2633_test.ml)
- [compiler/jscomp/test/gpr_3519_test.ml](../compiler/jscomp/test/gpr_3519_test.ml)
- [compiler/jscomp/test/gpr_4632.ml](../compiler/jscomp/test/gpr_4632.ml)
- [compiler/jscomp/test/gpr_5280_optimize_test.ml](../compiler/jscomp/test/gpr_5280_optimize_test.ml)
- [compiler/jscomp/test/gpr_return_type_unused_attribute.ml](../compiler/jscomp/test/gpr_return_type_unused_attribute.ml)
- [compiler/jscomp/test/guide_for_ext.ml](../compiler/jscomp/test/guide_for_ext.ml)
- [compiler/jscomp/test/hash_sugar_desugar.ml](../compiler/jscomp/test/hash_sugar_desugar.ml)
- [compiler/jscomp/test/include_side_effect.ml](../compiler/jscomp/test/include_side_effect.ml)
- [compiler/jscomp/test/include_side_effect_free.ml](../compiler/jscomp/test/include_side_effect_free.ml)
- [compiler/jscomp/test/inline_map2_test.ml](../compiler/jscomp/test/inline_map2_test.ml)
- [compiler/jscomp/test/inline_map_test.ml](../compiler/jscomp/test/inline_map_test.ml)
- [compiler/jscomp/test/map_find_test.ml](../compiler/jscomp/test/map_find_test.ml)
- [compiler/jscomp/test/mel_ast_variants.ml](../compiler/jscomp/test/mel_ast_variants.ml)
- [compiler/jscomp/test/method_chain.ml](../compiler/jscomp/test/method_chain.ml)
- [compiler/jscomp/test/module_as_class_ffi.ml](../compiler/jscomp/test/module_as_class_ffi.ml)
- [compiler/jscomp/test/mutable_uncurry_test.ml](../compiler/jscomp/test/mutable_uncurry_test.ml)
- [compiler/jscomp/test/ocaml_proto_test.ml](../compiler/jscomp/test/ocaml_proto_test.ml)
- [compiler/jscomp/test/ocaml_re_test.ml](../compiler/jscomp/test/ocaml_re_test.ml)
- [compiler/jscomp/test/option_encoding_test.ml](../compiler/jscomp/test/option_encoding_test.ml)
- [compiler/jscomp/test/poly_empty_array.ml](../compiler/jscomp/test/poly_empty_array.ml)
- [compiler/jscomp/test/polymorphism_test.ml](../compiler/jscomp/test/polymorphism_test.ml)
- [compiler/jscomp/test/ppx_apply_test.ml](../compiler/jscomp/test/ppx_apply_test.ml)
- [compiler/jscomp/test/pr_regression_test.ml](../compiler/jscomp/test/pr_regression_test.ml)
- [compiler/jscomp/test/preamble_test.ml](../compiler/jscomp/test/preamble_test.ml)
- [compiler/jscomp/test/queue_test.ml](../compiler/jscomp/test/queue_test.ml)
- [compiler/jscomp/test/rec_module_opt.ml](../compiler/jscomp/test/rec_module_opt.ml)
- [compiler/jscomp/test/recursive_module.ml](../compiler/jscomp/test/recursive_module.ml)
- [compiler/jscomp/test/regression_print.ml](../compiler/jscomp/test/regression_print.ml)
- [compiler/jscomp/test/splice_test.ml](../compiler/jscomp/test/splice_test.ml)
- [compiler/jscomp/test/string_get_set_test.ml](../compiler/jscomp/test/string_get_set_test.ml)
- [compiler/jscomp/test/string_test.ml](../compiler/jscomp/test/string_test.ml)
- [compiler/jscomp/test/test_array_primitive.ml](../compiler/jscomp/test/test_array_primitive.ml)
- [compiler/jscomp/test/test_case_set.ml](../compiler/jscomp/test/test_case_set.ml)
- [compiler/jscomp/test/test_external.ml](../compiler/jscomp/test/test_external.ml)
- [compiler/jscomp/test/test_external_unit.ml](../compiler/jscomp/test/test_external_unit.ml)
- [compiler/jscomp/test/test_ffi.ml](../compiler/jscomp/test/test_ffi.ml)
- [compiler/jscomp/test/test_js_ffi.ml](../compiler/jscomp/test/test_js_ffi.ml)
- [compiler/jscomp/test/test_per.ml](../compiler/jscomp/test/test_per.ml)
- [compiler/jscomp/test/test_react_case.ml](../compiler/jscomp/test/test_react_case.ml)
- [compiler/jscomp/test/test_scope.ml](../compiler/jscomp/test/test_scope.ml)
- [compiler/jscomp/test/test_string_map.ml](../compiler/jscomp/test/test_string_map.ml)
- [compiler/jscomp/test/test_unsafe_obj_ffi.ml](../compiler/jscomp/test/test_unsafe_obj_ffi.ml)
- [compiler/jscomp/test/tramp_fib.ml](../compiler/jscomp/test/tramp_fib.ml)
- [compiler/jscomp/test/unboxed_crash.ml](../compiler/jscomp/test/unboxed_crash.ml)
- [compiler/jscomp/test/uncurry_glob_test.ml](../compiler/jscomp/test/uncurry_glob_test.ml)
- [compiler/jscomp/test/unsafe_full_apply_primitive.ml](../compiler/jscomp/test/unsafe_full_apply_primitive.ml)

### raw_javascript (36)

- [compiler/jscomp/test/bs_auto_uncurry_test.ml](../compiler/jscomp/test/bs_auto_uncurry_test.ml)
- [compiler/jscomp/test/bs_hashtbl_string_test.ml](../compiler/jscomp/test/bs_hashtbl_string_test.ml)
- [compiler/jscomp/test/bs_ignore_effect.ml](../compiler/jscomp/test/bs_ignore_effect.ml)
- [compiler/jscomp/test/bs_ignore_test.ml](../compiler/jscomp/test/bs_ignore_test.ml)
- [compiler/jscomp/test/bs_node_string_buffer_test.ml](../compiler/jscomp/test/bs_node_string_buffer_test.ml)
- [compiler/jscomp/test/bs_rest_test.ml](../compiler/jscomp/test/bs_rest_test.ml)
- [compiler/jscomp/test/caml_compare_test.ml](../compiler/jscomp/test/caml_compare_test.ml)
- [compiler/jscomp/test/epsilon_test.ml](../compiler/jscomp/test/epsilon_test.ml)
- [compiler/jscomp/test/exception_raise_test.ml](../compiler/jscomp/test/exception_raise_test.ml)
- [compiler/jscomp/test/external_polyfill_test.ml](../compiler/jscomp/test/external_polyfill_test.ml)
- [compiler/jscomp/test/ffi_arity_test.ml](../compiler/jscomp/test/ffi_arity_test.ml)
- [compiler/jscomp/test/ffi_js_test.ml](../compiler/jscomp/test/ffi_js_test.ml)
- [compiler/jscomp/test/ffi_splice_test.ml](../compiler/jscomp/test/ffi_splice_test.ml)
- [compiler/jscomp/test/flow_parser_reg_test.ml](../compiler/jscomp/test/flow_parser_reg_test.ml)
- [compiler/jscomp/test/gbk.ml](../compiler/jscomp/test/gbk.ml)
- [compiler/jscomp/test/gpr_2682_test.ml](../compiler/jscomp/test/gpr_2682_test.ml)
- [compiler/jscomp/test/gpr_2731_test.ml](../compiler/jscomp/test/gpr_2731_test.ml)
- [compiler/jscomp/test/gpr_3492_test.ml](../compiler/jscomp/test/gpr_3492_test.ml)
- [compiler/jscomp/test/gpr_3980_test.ml](../compiler/jscomp/test/gpr_3980_test.ml)
- [compiler/jscomp/test/gpr_4442_test.ml](../compiler/jscomp/test/gpr_4442_test.ml)
- [compiler/jscomp/test/gpr_4931.ml](../compiler/jscomp/test/gpr_4931.ml)
- [compiler/jscomp/test/js_bool_test.ml](../compiler/jscomp/test/js_bool_test.ml)
- [compiler/jscomp/test/js_nullable_test.ml](../compiler/jscomp/test/js_nullable_test.ml)
- [compiler/jscomp/test/limits_test.ml](../compiler/jscomp/test/limits_test.ml)
- [compiler/jscomp/test/name_mangle_test.ml](../compiler/jscomp/test/name_mangle_test.ml)
- [compiler/jscomp/test/optional_ffi_test.ml](../compiler/jscomp/test/optional_ffi_test.ml)
- [compiler/jscomp/test/polymorphic_raw_test.ml](../compiler/jscomp/test/polymorphic_raw_test.ml)
- [compiler/jscomp/test/polyvar_convert.ml](../compiler/jscomp/test/polyvar_convert.ml)
- [compiler/jscomp/test/raw_output_test.ml](../compiler/jscomp/test/raw_output_test.ml)
- [compiler/jscomp/test/raw_pure_test.ml](../compiler/jscomp/test/raw_pure_test.ml)
- [compiler/jscomp/test/string_interp_test.ml](../compiler/jscomp/test/string_interp_test.ml)
- [compiler/jscomp/test/string_literal_print_test.ml](../compiler/jscomp/test/string_literal_print_test.ml)
- [compiler/jscomp/test/string_unicode_test.ml](../compiler/jscomp/test/string_unicode_test.ml)
- [compiler/jscomp/test/test_zero_nullable.ml](../compiler/jscomp/test/test_zero_nullable.ml)
- [compiler/jscomp/test/uncurry_external_test.ml](../compiler/jscomp/test/uncurry_external_test.ml)
- [compiler/jscomp/test/unsafe_ppx_test.ml](../compiler/jscomp/test/unsafe_ppx_test.ml)

### excluded_stdlib (32)

- [compiler/jscomp/test/a_filename_test.ml](../compiler/jscomp/test/a_filename_test.ml)
- [compiler/jscomp/test/argv_test.ml](../compiler/jscomp/test/argv_test.ml)
- [compiler/jscomp/test/class4_test.ml](../compiler/jscomp/test/class4_test.ml)
- [compiler/jscomp/test/class5_test.ml](../compiler/jscomp/test/class5_test.ml)
- [compiler/jscomp/test/class6_test.ml](../compiler/jscomp/test/class6_test.ml)
- [compiler/jscomp/test/class7_test.ml](../compiler/jscomp/test/class7_test.ml)
- [compiler/jscomp/test/class8_test.ml](../compiler/jscomp/test/class8_test.ml)
- [compiler/jscomp/test/class_fib_open_recursion_test.ml](../compiler/jscomp/test/class_fib_open_recursion_test.ml)
- [compiler/jscomp/test/complex_test.ml](../compiler/jscomp/test/complex_test.ml)
- [compiler/jscomp/test/digest_test.ml](../compiler/jscomp/test/digest_test.ml)
- [compiler/jscomp/test/empty_obj.ml](../compiler/jscomp/test/empty_obj.ml)
- [compiler/jscomp/test/gpr_1285_test.ml](../compiler/jscomp/test/gpr_1285_test.ml)
- [compiler/jscomp/test/gpr_2250_test.ml](../compiler/jscomp/test/gpr_2250_test.ml)
- [compiler/jscomp/test/if_used_test.ml](../compiler/jscomp/test/if_used_test.ml)
- [compiler/jscomp/test/inline_regression_test.ml](../compiler/jscomp/test/inline_regression_test.ml)
- [compiler/jscomp/test/large_obj_test.ml](../compiler/jscomp/test/large_obj_test.ml)
- [compiler/jscomp/test/lexer_test.ml](../compiler/jscomp/test/lexer_test.ml)
- [compiler/jscomp/test/libarg_test.ml](../compiler/jscomp/test/libarg_test.ml)
- [compiler/jscomp/test/obj_curry_test.ml](../compiler/jscomp/test/obj_curry_test.ml)
- [compiler/jscomp/test/obj_repr_test.ml](../compiler/jscomp/test/obj_repr_test.ml)
- [compiler/jscomp/test/obj_test.ml](../compiler/jscomp/test/obj_test.ml)
- [compiler/jscomp/test/opr_3576_test.ml](../compiler/jscomp/test/opr_3576_test.ml)
- [compiler/jscomp/test/opr_4560_test.ml](../compiler/jscomp/test/opr_4560_test.ml)
- [compiler/jscomp/test/parser_api_test.ml](../compiler/jscomp/test/parser_api_test.ml)
- [compiler/jscomp/test/scanf_io.ml](../compiler/jscomp/test/scanf_io.ml)
- [compiler/jscomp/test/scanf_reference_error_regression_test.ml](../compiler/jscomp/test/scanf_reference_error_regression_test.ml)
- [compiler/jscomp/test/scanf_test.ml](../compiler/jscomp/test/scanf_test.ml)
- [compiler/jscomp/test/test_filename.ml](../compiler/jscomp/test/test_filename.ml)
- [compiler/jscomp/test/test_internalOO.ml](../compiler/jscomp/test/test_internalOO.ml)
- [compiler/jscomp/test/test_simple_obj.ml](../compiler/jscomp/test/test_simple_obj.ml)
- [compiler/jscomp/test/tscanf_test.ml](../compiler/jscomp/test/tscanf_test.ml)
- [compiler/jscomp/test/unboxed_attribute_test.ml](../compiler/jscomp/test/unboxed_attribute_test.ml)

### javascript_extension (19)

- [compiler/jscomp/test/ast_js_mapper_test.ml](../compiler/jscomp/test/ast_js_mapper_test.ml)
- [compiler/jscomp/test/bs_rbset_int_bench.ml](../compiler/jscomp/test/bs_rbset_int_bench.ml)
- [compiler/jscomp/test/bs_set_bench.ml](../compiler/jscomp/test/bs_set_bench.ml)
- [compiler/jscomp/test/bs_sort_test.ml](../compiler/jscomp/test/bs_sort_test.ml)
- [compiler/jscomp/test/chain_code_test.ml](../compiler/jscomp/test/chain_code_test.ml)
- [compiler/jscomp/test/debug_keep_test.ml](../compiler/jscomp/test/debug_keep_test.ml)
- [compiler/jscomp/test/gpr_1728_test.ml](../compiler/jscomp/test/gpr_1728_test.ml)
- [compiler/jscomp/test/gpr_1943_test.ml](../compiler/jscomp/test/gpr_1943_test.ml)
- [compiler/jscomp/test/gpr_459_test.ml](../compiler/jscomp/test/gpr_459_test.ml)
- [compiler/jscomp/test/gpr_627_test.ml](../compiler/jscomp/test/gpr_627_test.ml)
- [compiler/jscomp/test/gpr_904_test.ml](../compiler/jscomp/test/gpr_904_test.ml)
- [compiler/jscomp/test/key_word_property.ml](../compiler/jscomp/test/key_word_property.ml)
- [compiler/jscomp/test/key_word_property2.ml](../compiler/jscomp/test/key_word_property2.ml)
- [compiler/jscomp/test/lazy_test.ml](../compiler/jscomp/test/lazy_test.ml)
- [compiler/jscomp/test/method_name_test.ml](../compiler/jscomp/test/method_name_test.ml)
- [compiler/jscomp/test/nested_obj_literal.ml](../compiler/jscomp/test/nested_obj_literal.ml)
- [compiler/jscomp/test/obj_literal_ppx.ml](../compiler/jscomp/test/obj_literal_ppx.ml)
- [compiler/jscomp/test/ppx_this_obj_test.ml](../compiler/jscomp/test/ppx_this_obj_test.ml)
- [compiler/jscomp/test/test_regex.ml](../compiler/jscomp/test/test_regex.ml)

### excluded_belt (7)

- [compiler/jscomp/test/belt_result_alias_test.ml](../compiler/jscomp/test/belt_result_alias_test.ml)
- [compiler/jscomp/test/bs_hashmap_test.ml](../compiler/jscomp/test/bs_hashmap_test.ml)
- [compiler/jscomp/test/bs_hashset_int_test.ml](../compiler/jscomp/test/bs_hashset_int_test.ml)
- [compiler/jscomp/test/bs_map_test.ml](../compiler/jscomp/test/bs_map_test.ml)
- [compiler/jscomp/test/bs_poly_mutable_map_test.ml](../compiler/jscomp/test/bs_poly_mutable_map_test.ml)
- [compiler/jscomp/test/gpr_2863_test.ml](../compiler/jscomp/test/gpr_2863_test.ml)
- [compiler/jscomp/test/gpr_4265_test.ml](../compiler/jscomp/test/gpr_4265_test.ml)

### recursive_modules (6)

- [compiler/jscomp/test/gpr_1539_test.ml](../compiler/jscomp/test/gpr_1539_test.ml)
- [compiler/jscomp/test/gpr_1717_test.ml](../compiler/jscomp/test/gpr_1717_test.ml)
- [compiler/jscomp/test/gpr_3931_test.ml](../compiler/jscomp/test/gpr_3931_test.ml)
- [compiler/jscomp/test/rec_module_test.ml](../compiler/jscomp/test/rec_module_test.ml)
- [compiler/jscomp/test/recursive_module_test.ml](../compiler/jscomp/test/recursive_module_test.ml)
- [compiler/jscomp/test/recursive_unbound_module_test.ml](../compiler/jscomp/test/recursive_unbound_module_test.ml)

### javascript_deriving (5)

- [compiler/jscomp/test/ast_abstract_test.ml](../compiler/jscomp/test/ast_abstract_test.ml)
- [compiler/jscomp/test/ast_js_mapper_poly_test.ml](../compiler/jscomp/test/ast_js_mapper_poly_test.ml)
- [compiler/jscomp/test/ast_mapper_defensive_test.ml](../compiler/jscomp/test/ast_mapper_defensive_test.ml)
- [compiler/jscomp/test/big_polyvar_test.ml](../compiler/jscomp/test/big_polyvar_test.ml)
- [compiler/jscomp/test/gpr_3142_test.ml](../compiler/jscomp/test/gpr_3142_test.ml)

### promises (5)

- [compiler/jscomp/test/js_blob_test.ml](../compiler/jscomp/test/js_blob_test.ml)
- [compiler/jscomp/test/js_formdata_test.ml](../compiler/jscomp/test/js_formdata_test.ml)
- [compiler/jscomp/test/js_promise_basic_test.ml](../compiler/jscomp/test/js_promise_basic_test.ml)
- [compiler/jscomp/test/ocaml_parsetree_test.ml](../compiler/jscomp/test/ocaml_parsetree_test.ml)
- [compiler/jscomp/test/ocaml_typedtree_test.ml](../compiler/jscomp/test/ocaml_typedtree_test.ml)

### javascript_module (2)

- [compiler/jscomp/test/js_val.ml](../compiler/jscomp/test/js_val.ml)
- [compiler/jscomp/test/relative_path.ml](../compiler/jscomp/test/relative_path.ml)

### javascript_runtime (2)

- [compiler/jscomp/test/int64_test.ml](../compiler/jscomp/test/int64_test.ml)
- [compiler/jscomp/test/string_runtime_test.ml](../compiler/jscomp/test/string_runtime_test.ml)

### marshal (1)

- [compiler/jscomp/test/test_unsupported_primitive.ml](../compiler/jscomp/test/test_unsupported_primitive.ml)

### react (1)

- [compiler/jscomp/test/gpr_3519_jsx_test.ml](../compiler/jscomp/test/gpr_3519_jsx_test.ml)

## Ported Python blackbox tests

Excluded from the Melange applicable 70% pass-rate calculation and test total.

Total: 18; pass: 18; fail: 0.

| Test | Upstream source | Status |
| --- | --- | --- |
| [tests/blackbox-py/complex-constant-inline.t](../tests/blackbox-py/complex-constant-inline.t) | [compiler/test/blackbox-tests/complex-constant-inline.t](../compiler/test/blackbox-tests/complex-constant-inline.t) | pass |
| [tests/blackbox-py/custom-predef.t](../tests/blackbox-py/custom-predef.t) | [compiler/test/blackbox-tests/custom-predef.t](../compiler/test/blackbox-tests/custom-predef.t) | pass |
| [tests/blackbox-py/exception-rethrow-identity.t](../tests/blackbox-py/exception-rethrow-identity.t) | MIT Python regression (no pinned upstream source) | pass |
| [tests/blackbox-py/float-negative-zero-formatting.t](../tests/blackbox-py/float-negative-zero-formatting.t) | MIT Python regression (no pinned upstream source) | pass |
| [tests/blackbox-py/function-assignment-const.t](../tests/blackbox-py/function-assignment-const.t) | [compiler/test/blackbox-tests/function-assignment-const.t](../compiler/test/blackbox-tests/function-assignment-const.t) | pass |
| [tests/blackbox-py/intoverflow.t](../tests/blackbox-py/intoverflow.t) | [compiler/test/blackbox-tests/intoverflow.t](../compiler/test/blackbox-tests/intoverflow.t) | pass |
| [tests/blackbox-py/opaque.t](../tests/blackbox-py/opaque.t) | [compiler/test/blackbox-tests/opaque.t](../compiler/test/blackbox-tests/opaque.t) | pass |
| [tests/blackbox-py/option-shape.t](../tests/blackbox-py/option-shape.t) | [compiler/test/blackbox-tests/option-shape.t](../compiler/test/blackbox-tests/option-shape.t) | pass |
| [tests/blackbox-py/print-exn.t](../tests/blackbox-py/print-exn.t) | [compiler/test/blackbox-tests/print-exn.t](../compiler/test/blackbox-tests/print-exn.t) | pass |
| [tests/blackbox-py/reserved-keywords.t](../tests/blackbox-py/reserved-keywords.t) | [compiler/test/blackbox-tests/reserved-keywords.t](../compiler/test/blackbox-tests/reserved-keywords.t) | pass |
| [tests/blackbox-py/stdlib-array.t](../tests/blackbox-py/stdlib-array.t) | [compiler/test/blackbox-tests/stdlib-array.t](../compiler/test/blackbox-tests/stdlib-array.t) | pass |
| [tests/blackbox-py/stdlib-bool.t](../tests/blackbox-py/stdlib-bool.t) | [compiler/test/blackbox-tests/stdlib-bool.t](../compiler/test/blackbox-tests/stdlib-bool.t) | pass |
| [tests/blackbox-py/stdout.t](../tests/blackbox-py/stdout.t) | [compiler/test/blackbox-tests/stdout.t](../compiler/test/blackbox-tests/stdout.t) | pass |
| [tests/blackbox-py/syntactic-function-arity.t](../tests/blackbox-py/syntactic-function-arity.t) | [compiler/test/blackbox-tests/syntactic-function-arity.t](../compiler/test/blackbox-tests/syntactic-function-arity.t) | pass |
| [tests/blackbox-py/unicode-in-regular-strings.t](../tests/blackbox-py/unicode-in-regular-strings.t) | [compiler/test/blackbox-tests/unicode-in-regular-strings.t](../compiler/test/blackbox-tests/unicode-in-regular-strings.t) | pass |
| [tests/blackbox-py/unit-arity-compilation.t](../tests/blackbox-py/unit-arity-compilation.t) | [compiler/test/blackbox-tests/unit-arity-compilation.t](../compiler/test/blackbox-tests/unit-arity-compilation.t) | pass |
| [tests/blackbox-py/using-stdlib.t](../tests/blackbox-py/using-stdlib.t) | [compiler/test/blackbox-tests/using-stdlib.t](../compiler/test/blackbox-tests/using-stdlib.t) | pass |
| [tests/blackbox-py/wrong-option-compilation.t](../tests/blackbox-py/wrong-option-compilation.t) | [compiler/test/blackbox-tests/wrong-option-compilation.t](../compiler/test/blackbox-tests/wrong-option-compilation.t) | pass |


## Reproduce

Run from the repository root with the project opam environment active:

```sh
python3 scripts/run_blackbox_py.py
python3 scripts/run_melange_suite.py
python3 scripts/suite_report.py --blackbox-results _build/melange-suite/blackbox-results.json
```
