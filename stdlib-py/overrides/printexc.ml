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


type t = exn = ..
let printers = Atomic.make []
external to_string_default : exn -> string = "caml_exn_to_string"
external exn_slot_id : exn -> int = "caml_exn_slot_id"
external exn_slot_name : exn -> string = "caml_exn_slot_name"
let register_printer printer = Atomic.set printers (printer :: Atomic.get printers)
let to_string exn =
  let rec loop = function
  | [] -> to_string_default exn
  | printer :: rest ->
      match printer exn with
      | Some text -> text
      | None | exception _ -> loop rest
  in loop (Atomic.get printers)
type raw_backtrace
external get_raw_backtrace : unit -> raw_backtrace = "caml_get_exception_raw_backtrace"
external raise_with_backtrace : exn -> raw_backtrace -> 'a = "%raise_with_backtrace"
external record_backtrace : bool -> unit = "caml_record_backtrace"
external backtrace_status : unit -> bool = "caml_backtrace_status"

external register_named_value : string -> (exn -> string) -> unit = "caml_register_named_value"
let () = register_named_value "Printexc.to_string" to_string
