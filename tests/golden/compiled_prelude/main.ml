(* SPDX-License-Identifier: MIT *)
[@@@warning "-52"]
let check value = if value then print_endline "ok" else failwith "check"
exception Payload of int * string
let () =
  let count = ref 0 in
  let cell = lazy (incr count; 42) in
  check (not (Lazy.is_val cell));
  check (Lazy.force cell = 42 && Lazy.force cell = 42 && !count = 1 && Lazy.is_val cell);
  check (Lazy.force (Lazy.from_val 7) = 7);
  check (Lazy.force (Lazy.from_fun (fun () -> 8)) = 8);
  let error = Payload (4, "hello") in
  let failed = lazy (raise error) in
  let force () = try ignore (Lazy.force failed); false with e -> e == error in
  check (force () && force () && not (Lazy.is_val failed));
  let rec recursive = lazy (Lazy.force recursive) in
  check (try ignore (Lazy.force recursive); false with Lazy.Undefined -> true);
  let finalized = ref 0 in
  check (Fun.protect (fun () -> 42) ~finally:(fun () -> incr finalized) = 42);
  check (try Fun.protect (fun () -> raise error) ~finally:(fun () -> incr finalized) with e -> e == error);
  check (!finalized = 2);
  check (try Fun.protect (fun () -> raise error) ~finally:(fun () -> failwith "final")
         with Fun.Finally_raised (Failure "final") -> true | _ -> false);
  print_endline (Printexc.to_string error);
  check (Printexc.exn_slot_name error = "Compiled_prelude.Payload" ||
         Printexc.exn_slot_name error = "Main.Payload");
  check (Printexc.exn_slot_id error = Printexc.exn_slot_id (Payload (5, "")));
  Printexc.register_printer (function Payload _ -> Some "payload" | _ -> None);
  print_endline (Printexc.to_string error);
  let calls = ref 0 in
  let memo = Seq.memoize (fun () -> incr calls; Seq.Cons (9, Seq.empty)) in
  check ((match memo () with Seq.Cons (9, _) -> true | _ -> false) && (match memo () with Seq.Cons (9, _) -> true | _ -> false) && !calls = 1);
  let once = Seq.once (List.to_seq [1]) in
  ignore (once ());
  check (try ignore (once ()); false with Seq.Forced_twice -> true);
  check (Option.map succ (Some 1) = Some 2 && Result.map succ (Ok 1) = Ok 2);
  check (Either.map ~left:succ ~right:succ (Either.Left 1) = Either.Left 2);
  check (Int.equal 3 (Int.add 1 2) && Int32.add 1l 2l = 3l && Int64.add 1L 2L = 3L);
  check (Float.is_nan Float.nan && Float.Array.length (Float.Array.make 3 1.) = 3);
  check (Char.uppercase_ascii 'a' = 'A' && Uchar.to_int (Uchar.of_int 65) = 65);
  check (Bool.equal true (bool_of_string "true") && Unit.equal () ());
  let atomic = Atomic.make 1 in
  Atomic.incr atomic;
  check (Atomic.get atomic = 2 && Sys.opaque_identity 42 = 42);
  print_endline "prelude"
