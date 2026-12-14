(* SPDX-License-Identifier: MIT *)
type eq =
  | Eq : 'a * 'a -> eq
  | Neq : 'a * 'a -> eq
  | StrictEq : 'a * 'a -> eq
  | StrictNeq : 'a * 'a -> eq
  | Ok : bool -> eq
  | Approx : float * float -> eq
  | ApproxThreshold : float * float * float -> eq
  | ThrowAny : (unit -> unit) -> eq
  | Fail : unit -> eq
  | FailWith : string -> eq

type pair_suites = (string * (unit -> eq)) list

(** Run in list order, reporting each case. Unexpected exceptions fail the case.
    After all cases in a failing suite have run, exit with status 1. Thus later
    suite registrations in the same process do not run after a failed suite. *)
val from_suites : string -> (string * (unit -> unit)) list -> unit
val from_pair_suites : string -> pair_suites -> unit

val eq_suites : test_id:int ref -> suites:pair_suites ref -> string -> 'b -> 'b -> unit
val bool_suites : test_id:int ref -> suites:pair_suites ref -> string -> bool -> unit
val throw_suites : test_id:int ref -> suites:pair_suites ref -> string -> (unit -> unit) -> unit
