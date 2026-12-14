<!-- SPDX-License-Identifier: MIT -->
# NAT-804 primitive handoff

This is a source-declaration inventory of all 45 Python-preprocessed units,
including both implementations and signatures. Declarations are extracted with
OCaml Parse/Ast_iterator (scripts/stdlib_primitives.ml); comments and strings
cannot add entries. A regression compares this table to all parsed sources.
It lists **every** first
external symbol (the compiler dispatch name), including already supported
builtins; it does not claim all entries are missing. NAT-805 must compare this
set with the backend/runtime dispatcher and census compiler-generated calls.
Secondary native C entry names and noalloc/unboxed attributes do not select
Python runtime calls. No JavaScript foreign declarations remain.

New runtime contracts:
- caml_string_concat: concatenate OCaml strings with byte semantics.
- caml_string_of_int: signed 32-bit decimal text.
- caml_print_endline / caml_prerr_endline: output text and newline to the
  appropriate channel, preserving flush semantics.
- caml_exn_fields: format exception payload fields for Printexc's default printer.
- caml_sys_random_seed: acquire non-cryptographic initialization entropy.
- caml_random_seed_digest: MD5 of OCaml bytes, return its 16 raw bytes as an
  OCaml string (UTF-8/surrogateescape). Python Random uses OCaml 5.3.0's
  two-suffix byte seed mixing and L64X128; it does not import Digest.
- caml_sys_os_type / caml_sys_getenv_opt: Python platform/environment values,
  with an absent environment variable represented as OCaml None.
- caml_lazy_force / caml_lazy_force_val / caml_lazy_is_val: use the Python lazy
  representation, cache results and exceptions (force), preserve Undefined on
  recursive forcing; force_val retains the upstream unspecified failure state.
- Math replacements use the corresponding caml_*_float OCaml contracts
  (IEEE special values and OCaml exceptions), never bare Python math behavior.
- caml_oo_new_object_tag_block is declared only for excluded CamlinternalOO;
  no M5 object runtime is promised.

Runtime work remains with NAT-806 (bytes/string), NAT-807 (comparison/hash),
NAT-808 (fixed-width arithmetic/arrays), NAT-809 (system/channels),
NAT-810 (numeric text/math), and NAT-812 (prelude/lazy/exception bootstrap).
The table is a conservative complete declaration handoff to those issues.

| Unit | External dispatch symbols |
| --- | --- |
| Array | `%array_length`, `%array_safe_get`, `%array_safe_set`, `%array_unsafe_get`, `%array_unsafe_set`, `%floatarray_length`, `%floatarray_safe_get`, `%floatarray_safe_set`, `%floatarray_unsafe_get`, `%floatarray_unsafe_set`, `caml_array_append`, `caml_array_blit`, `caml_array_concat`, `caml_array_create_float`, `caml_array_make`, `caml_array_sub`, `caml_floatarray_create` |
| ArrayLabels | `%array_length`, `%array_safe_get`, `%array_safe_set`, `%array_unsafe_get`, `%array_unsafe_set`, `%floatarray_length`, `%floatarray_safe_get`, `%floatarray_safe_set`, `%floatarray_unsafe_get`, `%floatarray_unsafe_set`, `caml_array_create_float`, `caml_array_make`, `caml_floatarray_create` |
| Bool | `%andint`, `%boolnot`, `%orint`, `%sequand`, `%sequor`, `%xorint`, `caml_hash` |
| Buffer | `%bswap16`, `%bswap_int32`, `%bswap_int64`, `%bytes_safe_set`, `%bytes_unsafe_set`, `%caml_bytes_set16`, `%caml_bytes_set16u`, `%caml_bytes_set32`, `%caml_bytes_set32u`, `%caml_bytes_set64`, `%caml_bytes_set64u` |
| Bytes | `%bswap16`, `%bswap_int32`, `%bswap_int64`, `%bytes_length`, `%bytes_of_string`, `%bytes_safe_get`, `%bytes_safe_set`, `%bytes_to_string`, `%bytes_unsafe_get`, `%bytes_unsafe_set`, `%caml_bytes_get16`, `%caml_bytes_get16u`, `%caml_bytes_get32`, `%caml_bytes_get64`, `%caml_bytes_set16`, `%caml_bytes_set16u`, `%caml_bytes_set32`, `%caml_bytes_set64`, `%identity`, `%string_length`, `caml_blit_bytes`, `caml_blit_string`, `caml_bytes_equal`, `caml_create_bytes`, `caml_fill_bytes` |
| BytesLabels | `%bytes_length`, `%bytes_safe_get`, `%bytes_safe_set`, `%bytes_unsafe_get`, `%bytes_unsafe_set`, `caml_blit_bytes`, `caml_blit_string`, `caml_create_bytes`, `caml_fill_bytes` |
| CamlinternalAtomic | `%addint`, `%eq`, `%ignore` |
| CamlinternalFormat | `caml_format_float`, `caml_format_int`, `caml_hexstring_of_float`, `caml_int32_format`, `caml_int64_format`, `caml_nativeint_format` |
| CamlinternalLazy | `caml_lazy_force`, `caml_lazy_force_val`, `caml_lazy_is_val`, `caml_lazy_register_undefined` |
| Char | `%bytes_to_string`, `%bytes_unsafe_set`, `%identity`, `caml_create_bytes`, `caml_hash` |
| Float | `%absfloat`, `%addfloat`, `%compare`, `%divfloat`, `%floatarray_length`, `%floatarray_safe_get`, `%floatarray_safe_set`, `%floatarray_unsafe_get`, `%floatarray_unsafe_set`, `%floatofint`, `%intoffloat`, `%mulfloat`, `%negfloat`, `%subfloat`, `caml_acos_float`, `caml_acosh_float`, `caml_asin_float`, `caml_asinh_float`, `caml_atan2_float`, `caml_atan_float`, `caml_atanh_float`, `caml_cbrt_float`, `caml_ceil_float`, `caml_classify_float`, `caml_copysign_float`, `caml_cos_float`, `caml_cosh_float`, `caml_erf_float`, `caml_erfc_float`, `caml_exp2_float`, `caml_exp_float`, `caml_expm1_float`, `caml_float_of_string`, `caml_floatarray_blit`, `caml_floatarray_create`, `caml_floatarray_make`, `caml_floor_float`, `caml_fma_float`, `caml_fmod_float`, `caml_frexp_float`, `caml_hash`, `caml_hypot_float`, `caml_int64_float_of_bits`, `caml_ldexp_float`, `caml_log10_float`, `caml_log1p_float`, `caml_log2_float`, `caml_log_float`, `caml_modf_float`, `caml_nextafter_float`, `caml_power_float`, `caml_round_float`, `caml_signbit_float`, `caml_sin_float`, `caml_sinh_float`, `caml_sqrt_float`, `caml_tan_float`, `caml_tanh_float`, `caml_trunc_float` |
| Hashtbl | `caml_hash` |
| Int | `%addint`, `%andint`, `%asrint`, `%divint`, `%floatofint`, `%int64_to_int`, `%intoffloat`, `%lslint`, `%lsrint`, `%modint`, `%mulint`, `%negint`, `%orint`, `%predint`, `%subint`, `%succint`, `%xorint`, `caml_format_int`, `caml_hash` |
| Int32 | `%int32_add`, `%int32_and`, `%int32_asr`, `%int32_div`, `%int32_lsl`, `%int32_lsr`, `%int32_mod`, `%int32_mul`, `%int32_neg`, `%int32_of_int`, `%int32_or`, `%int32_sub`, `%int32_to_int`, `%int32_xor`, `caml_hash`, `caml_int32_bits_of_float`, `caml_int32_float_of_bits`, `caml_int32_format`, `caml_int32_of_float`, `caml_int32_of_string`, `caml_int32_to_float` |
| Int64 | `%int64_add`, `%int64_and`, `%int64_asr`, `%int64_div`, `%int64_lsl`, `%int64_lsr`, `%int64_mod`, `%int64_mul`, `%int64_neg`, `%int64_of_int`, `%int64_of_int32`, `%int64_of_nativeint`, `%int64_or`, `%int64_sub`, `%int64_to_int`, `%int64_to_int32`, `%int64_to_nativeint`, `%int64_xor`, `caml_hash`, `caml_int64_bits_of_float`, `caml_int64_float_of_bits`, `caml_int64_format`, `caml_int64_of_float`, `caml_int64_of_string`, `caml_int64_to_float` |
| Lazy | `%lazy_force`, `caml_lazy_from_fun` |
| Mutex | `%reraise` |
| Printexc | `%raise_with_backtrace`, `caml_backtrace_status`, `caml_exn_slot_id`, `caml_exn_slot_name`, `caml_exn_to_string`, `caml_get_exception_raw_backtrace`, `caml_record_backtrace`, `caml_register_named_value` |
| Random | `%identity`, `caml_random_seed_digest`, `caml_sys_random_seed` |
| Stdlib | `%absfloat`, `%addfloat`, `%addint`, `%andint`, `%apply`, `%asrint`, `%boolnot`, `%bs_max`, `%bs_min`, `%bs_ref_field0`, `%bs_ref_setfield0`, `%bytes_length`, `%bytes_to_string`, `%compare`, `%decr`, `%divfloat`, `%divint`, `%eq`, `%equal`, `%field0`, `%field1`, `%floatofint`, `%greaterequal`, `%greaterthan`, `%identity`, `%ignore`, `%incr`, `%intoffloat`, `%lessequal`, `%lessthan`, `%loc_FILE`, `%loc_FUNCTION`, `%loc_LINE`, `%loc_LOC`, `%loc_MODULE`, `%loc_POS`, `%lslint`, `%lsrint`, `%makemutable`, `%modint`, `%mulfloat`, `%mulint`, `%negfloat`, `%negint`, `%noteq`, `%notequal`, `%orint`, `%predint`, `%raise`, `%raise_notrace`, `%revapply`, `%sequand`, `%sequor`, `%string_length`, `%string_safe_get`, `%subfloat`, `%subint`, `%succint`, `%xorint`, `caml_acos_float`, `caml_acosh_float`, `caml_asin_float`, `caml_asinh_float`, `caml_atan2_float`, `caml_atan_float`, `caml_atanh_float`, `caml_blit_bytes`, `caml_ceil_float`, `caml_classify_float`, `caml_copysign_float`, `caml_cos_float`, `caml_cosh_float`, `caml_create_bytes`, `caml_exp_float`, `caml_expm1_float`, `caml_float_of_string`, `caml_floor_float`, `caml_fmod_float`, `caml_format_float`, `caml_frexp_float`, `caml_hypot_float`, `caml_input_value`, `caml_int_of_string`, `caml_ldexp_float`, `caml_log10_float`, `caml_log1p_float`, `caml_log_float`, `caml_ml_channel_size`, `caml_ml_channel_size_64`, `caml_ml_close_channel`, `caml_ml_flush`, `caml_ml_input`, `caml_ml_input_char`, `caml_ml_input_int`, `caml_ml_input_scan_line`, `caml_ml_open_descriptor_in`, `caml_ml_open_descriptor_out`, `caml_ml_out_channels_list`, `caml_ml_output`, `caml_ml_output_bytes`, `caml_ml_output_char`, `caml_ml_output_int`, `caml_ml_pos_in`, `caml_ml_pos_in_64`, `caml_ml_pos_out`, `caml_ml_pos_out_64`, `caml_ml_seek_in`, `caml_ml_seek_in_64`, `caml_ml_seek_out`, `caml_ml_seek_out_64`, `caml_ml_set_binary_mode`, `caml_ml_set_channel_name`, `caml_modf_float`, `caml_output_value`, `caml_power_float`, `caml_prerr_endline`, `caml_print_endline`, `caml_register_named_value`, `caml_sin_float`, `caml_sinh_float`, `caml_sqrt_float`, `caml_string_concat`, `caml_string_of_int`, `caml_sys_do_at_exit`, `caml_sys_exit`, `caml_sys_exit_with_callbacks`, `caml_sys_open`, `caml_tan_float`, `caml_tanh_float` |
| String | `%caml_string_get16`, `%caml_string_get32`, `%caml_string_get64`, `%string_length`, `%string_safe_get`, `%string_unsafe_get`, `caml_blit_string`, `caml_string_equal`, `caml_string_hash` |
| StringLabels | `%string_length`, `%string_safe_get`, `%string_unsafe_get`, `caml_blit_string` |
| Sys | `%backend_type`, `%big_endian`, `%identity`, `%int_size`, `%opaque`, `%ostype_cygwin`, `%ostype_unix`, `%ostype_win32`, `%sys_argv`, `%word_size`, `caml_install_signal_handler`, `caml_ml_enable_runtime_warnings`, `caml_ml_runtime_warnings_enabled`, `caml_runtime_parameters`, `caml_runtime_variant`, `caml_sys_chdir`, `caml_sys_convert_signal_number`, `caml_sys_executable_name`, `caml_sys_file_exists`, `caml_sys_getcwd`, `caml_sys_getenv`, `caml_sys_getenv_opt`, `caml_sys_is_directory`, `caml_sys_is_regular_file`, `caml_sys_mkdir`, `caml_sys_os_type`, `caml_sys_read_directory`, `caml_sys_remove`, `caml_sys_rename`, `caml_sys_rev_convert_signal_number`, `caml_sys_rmdir`, `caml_sys_system_command`, `caml_sys_time` |
| Uchar | `%identity`, `caml_format_int`, `caml_hash` |

NAT-811: `overrides/list.ml` changes only init to an accumulator/reverse loop;
it adds no externals. All ten collection/labelled modules have zero missing
runtime dispatch entries in the generated census.

NAT-813 Round 2 exposes int/int32/int64 range APIs and 32-bit nativeint draws,
bounds and ranges. The only additional external is `%identity` for conversions
between identical int32/nativeint runtime representations; no new Pccall is
introduced. Nativebits includes the sign bit, matching OCaml 5.3's 32-bit branch.
Hashtbl startup randomization uses existing Sys.getenv_opt/String.contains operations.
