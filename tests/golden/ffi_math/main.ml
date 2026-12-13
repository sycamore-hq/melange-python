(* SPDX-License-Identifier: MIT *)
external sqrt : float -> float = "sqrt" [@@py.module "math"]
external pi : float = "pi" [@@mel.module "math"]
external path : string -> string = "Path" [@@py.module "pathlib"]
external basename : string -> string = "basename" [@@py.module "os.path"]
external join : string -> string -> string = "join" [@@py.module "os"] [@@py.scope "path"]
external length : string -> int = "len" [@@py.module "builtins"]
external int_of_float : float -> int = "int" [@@py.module "builtins"]
external unit_sqrt : float -> unit = "sqrt" [@@py.module "math"]
let _mel_py_0 = 42
let math = 7
let () =
  assert (sqrt 81. = 9.); assert (pi > 3.);
  assert (basename (join "a" "b") = "b");
  assert (length (basename "hello") = 5);
  ignore (path "notes"); assert (unit_sqrt 4. = ());
  assert (_mel_py_0 = 42 && math = 7);
  let f = sqrt in assert (f 16. = 4.);
  assert (int_of_float 9. = 9);
  print_endline "ffi_math ok"
