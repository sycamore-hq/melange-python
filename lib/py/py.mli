(* SPDX-License-Identifier: MIT *)
(** Python foreign exceptions. *)
module Exn : sig
  type t
  exception Error of t
  val name : t -> string
  val message : t -> string
end
