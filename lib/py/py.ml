(* SPDX-License-Identifier: MIT *)
module Exn = struct
  type t
  exception Error of t
  external name : t -> string = "caml_py_exn_name"
  external message : t -> string = "caml_py_exn_message"
end
