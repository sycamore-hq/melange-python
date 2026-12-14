(**************************************************************************)
(*                                                                        *)
(*                                 OCaml                                  *)
(*                                                                        *)
(*             Xavier Leroy, projet Cristal, INRIA Rocquencourt           *)
(*                                                                        *)
(*   Copyright 1996 Institut National de Recherche en Informatique et     *)
(*     en Automatique.                                                    *)
(*                                                                        *)
(*   All rights reserved.  This file is distributed under the terms of    *)
(*   the GNU Lesser General Public License version 2.1, with the          *)
(*   special exception on linking described in the file LICENSE.          *)
(*                                                                        *)
(**************************************************************************)


(** Sequential bootstrap: native trace formatting is unavailable. *)
type t = exn = ..
val to_string : exn -> string
val register_printer : (exn -> string option) -> unit
val exn_slot_id : exn -> int
val exn_slot_name : exn -> string
type raw_backtrace
val get_raw_backtrace : unit -> raw_backtrace
val raise_with_backtrace : exn -> raw_backtrace -> 'a
val record_backtrace : bool -> unit
val backtrace_status : unit -> bool
