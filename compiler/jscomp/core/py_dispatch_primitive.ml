(* Copyright (C) 2026 Nathan Sculli
 *
 * This program is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public
 * License along with this program. If not, see
 * <https://www.gnu.org/licenses/>. *)

(* Fail closed: this table is deliberately independent of the JS dispatcher. *)
open Import

let runtime ~loc name args =
  let fn = match name with
  | "caml_compare" -> "caml_compare.caml_compare"
  | "caml_equal" -> "caml_compare.caml_equal"
  | "caml_notequal" -> "caml_compare.caml_notequal"
  | "caml_lessthan" -> "caml_compare.caml_lessthan"
  | "caml_lessequal" -> "caml_compare.caml_lessequal"
  | "caml_greaterthan" -> "caml_compare.caml_greaterthan"
  | "caml_greaterequal" -> "caml_compare.caml_greaterequal"
  | "caml_min" -> "caml_compare.caml_min"
  | "caml_max" -> "caml_compare.caml_max"
  | "caml_hash" -> "caml_hash.caml_hash"
  | "caml_string_hash" -> "caml_hash.caml_string_hash"
  | "caml_py_exn_name" -> "caml_exceptions.python_exception_name"
  | "caml_py_exn_message" -> "caml_exceptions.python_exception_message"
  | "log" -> "print_endline"
  | "caml_make_vect" | "caml_array_make" -> "caml_array.caml_array_make"
  | "caml_array_create_float" -> "caml_array.caml_array_create_float"
  | "caml_array_sub" -> "caml_array.caml_array_sub"
  | "caml_array_append" -> "caml_array.caml_array_append"
  | "caml_array_concat" -> "caml_array.caml_array_concat"
  | "caml_array_blit" -> "caml_array.caml_array_blit"
  | "caml_array_fill" -> "caml_array.caml_array_fill"
  | "caml_array_get" -> "caml_array.caml_array_get"
  | "caml_array_set" -> "caml_array.caml_array_set"
  | "caml_floatarray_create" -> "caml_array.caml_floatarray_create"
  | "caml_floatarray_make" -> "caml_array.caml_floatarray_make"
  | "caml_floatarray_blit" -> "caml_array.caml_floatarray_blit"
  | "caml_int32_compare" -> "caml_int32.compare"
  | "caml_int32_bswap" -> "caml_int32.bswap"
  | "caml_int32_bits_of_float" -> "caml_int32.bits_of_float"
  | "caml_int32_float_of_bits" -> "caml_int32.float_of_bits"
  | "caml_int32_of_float" -> "caml_int32.of_float"
  | "caml_int32_to_float" -> "caml_int32.to_float"
  | "caml_int64_compare" -> "caml_int64.compare"
  | "caml_int64_bswap" -> "caml_int64.bswap"
  | "caml_int64_bits_of_float" -> "caml_int64.bits_of_float"
  | "caml_int64_float_of_bits" -> "caml_int64.float_of_bits"
  | "caml_int64_of_float" -> "caml_int64.of_float"
  | "caml_int64_to_float" -> "caml_int64.to_float"
  | "caml_int64_format" -> "caml_int64.format"
  | "caml_int_compare" -> "caml_format.compare"
  | "caml_bool_compare" -> "caml_format.compare"
  | "caml_float_compare" -> "caml_float.compare"
  | "caml_classify_float" -> "caml_float.classify"
  | "caml_abs_float" -> "caml_float.abs"
  | "caml_float_of_int" -> "caml_float.of_int"
  | "caml_int_of_float" -> "caml_float.to_int"
  | "caml_bytes_of_string" -> "caml_bytes.of_string"
  | "caml_string_of_bytes" -> "caml_bytes.to_string"
  | "caml_bytes_create" | "caml_create_bytes" -> "caml_bytes.create"
  | "caml_fill_bytes" -> "caml_bytes.fill"
  | "caml_blit_bytes" -> "caml_bytes.blit"
  | "caml_blit_string" -> "caml_bytes.blit_string"
  | "caml_string_concat" -> "caml_string.concat"
  | "caml_string_compare" -> "caml_string.compare"
  | "caml_string_equal" -> "caml_string.equal"
  | "caml_string_notequal" -> "caml_string.notequal"
  | "caml_string_lessthan" -> "caml_string.lessthan"
  | "caml_string_lessequal" -> "caml_string.lessequal"
  | "caml_string_greaterthan" -> "caml_string.greaterthan"
  | "caml_string_greaterequal" -> "caml_string.greaterequal"
  | "caml_string_get" -> "caml_string.get"
  | "caml_bytes_compare" -> "caml_bytes.compare"
  | "caml_bytes_equal" -> "caml_bytes.equal"
  | "caml_bytes_notequal" -> "caml_bytes.notequal"
  | "caml_bytes_lessthan" -> "caml_bytes.lessthan"
  | "caml_bytes_lessequal" -> "caml_bytes.lessequal"
  | "caml_bytes_greaterthan" -> "caml_bytes.greaterthan"
  | "caml_bytes_greaterequal" -> "caml_bytes.greaterequal"
  | "caml_bytes_get" -> "caml_bytes.get"
  | "caml_bytes_set" -> "caml_bytes.set"
  | "caml_format_int" -> "caml_format.format_int"
  | "caml_format_float" -> "caml_format.format_float"
  | "caml_int_of_string" -> "caml_format.int_of_string"
  | "caml_float_of_string" -> "caml_format.float_of_string"
  | "caml_fmod_float" -> "caml_float.fmod"
  | "caml_copysign_float" -> "caml_float.copysign"
  | "caml_power_float" -> "caml_float.power"
  | "caml_sqrt_float" -> "caml_float.sqrt"
  | "caml_ceil_float" -> "caml_float.ceil"
  | "caml_floor_float" -> "caml_float.floor"
  | "caml_exp_float" -> "caml_float.exp"
  | "caml_log_float" -> "caml_float.log"
  | "caml_log10_float" -> "caml_float.log10"
  | "caml_sin_float" -> "caml_float.sin"
  | "caml_cos_float" -> "caml_float.cos"
  | "caml_tan_float" -> "caml_float.tan"
  | "caml_asin_float" -> "caml_float.asin"
  | "caml_acos_float" -> "caml_float.acos"
  | "caml_atan_float" -> "caml_float.atan"
  | "caml_atan2_float" -> "caml_float.atan2"
  | "caml_add_float" -> "caml_float.add"
  | "caml_sub_float" -> "caml_float.sub"
  | "caml_mul_float" -> "caml_float.mul"
  | "caml_div_float" -> "caml_float.div"
  | "caml_expm1_float" -> "caml_float.expm1"
  | "caml_log1p_float" -> "caml_float.log1p"
  | "caml_hypot_float" -> "caml_float.hypot"
  | "caml_acosh_float" -> "caml_float.acosh"
  | "caml_asinh_float" -> "caml_float.asinh"
  | "caml_atanh_float" -> "caml_float.atanh"
  | "caml_cbrt_float" -> "caml_float.cbrt"
  | "caml_cosh_float" -> "caml_float.cosh"
  | "caml_sinh_float" -> "caml_float.sinh"
  | "caml_tanh_float" -> "caml_float.tanh"
  | "caml_erf_float" -> "caml_float.erf"
  | "caml_erfc_float" -> "caml_float.erfc"
  | "caml_exp2_float" -> "caml_float.exp2"
  | "caml_log2_float" -> "caml_float.log2"
  | "caml_frexp_float" -> "caml_float.frexp"
  | "caml_modf_float" -> "caml_float.modf"
  | "caml_nextafter_float" -> "caml_float.nextafter"
  | "caml_signbit_float" -> "caml_float.signbit"
  | "caml_trunc_float" -> "caml_float.trunc"
  | "caml_round_float" -> "caml_float.round"
  | "caml_ldexp_float" -> "caml_float.ldexp"
  | "caml_fma_float" -> "caml_float.fma"
  | "caml_int32_format" -> "caml_format.int32_format"
  | "caml_int64_format" -> "caml_format.int64_format"
  | "caml_nativeint_format" -> "caml_format.nativeint_format"
  | "caml_int32_of_string" -> "caml_format.int32_of_string"
  | "caml_int64_of_string" -> "caml_format.int64_of_string"
  | "caml_string_of_int" -> "caml_format.string_of_int"
  | "caml_hexstring_of_float" -> "caml_float.hexstring_of_float"
  | _ -> Location.raise_errorf ~loc
      "melange-python: unsupported Pccall primitive %s" name
  in Py.Runtime (fn, args)


let translate ~loc name args =
  let op = match name with
    | "caml_eq_float" | "caml_bool_equal" -> Some Py.Eq
    | "caml_neq_float" | "caml_bool_notequal" -> Some Py.NotEq
    | "caml_lt_float" | "caml_bool_lessthan" -> Some Py.Lt
    | "caml_le_float" | "caml_bool_lessequal" -> Some Py.LtE
    | "caml_gt_float" | "caml_bool_greaterthan" -> Some Py.Gt
    | "caml_ge_float" | "caml_bool_greaterequal" -> Some Py.GtE
    | _ -> None in
  match op, args with
  | Some op, [a; b] -> Py.Compare (op, a, b)
  | Some _, _ -> Location.raise_errorf ~loc
      "melange-python: invalid arity for Pccall primitive %s" name
  | None, _ -> runtime ~loc name args
