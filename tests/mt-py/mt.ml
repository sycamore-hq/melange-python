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

(* Inspect Python's value representation without Obj or a JavaScript runtime.
   reprlib bounds recursive/cyclic containers; strings use double quotes. *)
let repr x = ([%py.raw {|lambda x: ('true' if x else 'false') if isinstance(x, bool) else (__import__('json').dumps(x, ensure_ascii=True) if isinstance(x, str) else __import__('reprlib').repr(x))|}] : 'a -> string) x

external abs_float : float -> float = "abs" [@@py.module "builtins"]

let result passed a b = if passed then None else Some (repr a ^ " vs " ^ repr b)
let throws fn = try fn (); false with _ -> true

(* Upstream falls back to deep equality when tolerance fails. Float.equal
   includes equal infinities and two NaNs, unlike structural float (=). *)
let close_enough threshold a b =
  Float.equal a b || abs_float (a -. b) < threshold

let check = function
  | Eq (a, b) -> result (a = b) a b
  | Neq (a, b) -> result (a <> b) a b
  | StrictEq (a, b) -> result (a == b) a b
  | StrictNeq (a, b) -> result (a != b) a b
  | Ok b -> result b b true
  | Approx (a, b) -> result (close_enough 0.0000001 a b) a b
  | ApproxThreshold (t, a, b) -> result (close_enough t a b) a b
  | ThrowAny fn -> if throws fn then None else Some "returned normally vs exception"
  | Fail () -> Some "failed vs success"
  | FailWith msg -> Some (msg ^ " vs success")

let run _suite cases check_case =
  let failed = ref false in
  List.iter (fun (name, code) ->
    let failure =
      try check_case code with exn ->
        Some ("exception " ^ Printexc.to_string exn ^ " vs success")
    in
    match failure with
    | None -> print_endline ("PASS " ^ name)
    | Some message ->
        failed := true;
        print_endline ("FAIL " ^ name ^ ": " ^ message)
  ) cases;
  if !failed then exit 1

let from_suites name cases = run name cases (fun code -> code (); None)
let from_pair_suites name cases = run name cases (fun code -> check (code ()))

let eq_suites ~test_id ~suites loc x y =
  incr test_id;
  suites := (loc ^ " id " ^ string_of_int !test_id, fun () -> Eq (x, y)) :: !suites
let bool_suites ~test_id ~suites loc x =
  incr test_id;
  suites := (loc ^ " id " ^ string_of_int !test_id, fun () -> Ok x) :: !suites
let throw_suites ~test_id ~suites loc x =
  incr test_id;
  suites := (loc ^ " id " ^ string_of_int !test_id, fun () -> ThrowAny x) :: !suites
