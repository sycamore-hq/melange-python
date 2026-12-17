(* SPDX-License-Identifier: MIT *)
external sqrt : float -> float = "sqrt" [@@py.module "math"]
external python_str : float -> string = "str" [@@py.module "builtins"]

(* Python str preserves the full square-root result; print_float rounds it. *)
let () = print_endline (python_str (sqrt 2.0))
