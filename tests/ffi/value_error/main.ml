(* SPDX-License-Identifier: MIT *)
external parse_int : string -> int = "int" [@@py.module "builtins"]
let () =
  try ignore (parse_int "x") with
  | Py.Exn.Error e ->
      print_endline (Py.Exn.name e);
      print_endline (Py.Exn.message e)
