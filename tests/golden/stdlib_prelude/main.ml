(* SPDX-License-Identifier: MIT *)
let apply f x = (Sys.opaque_identity f) x
let apply2 f x y = (Sys.opaque_identity f) x y
let say b = print_endline (string_of_bool b)
let () =
  print_string "prints:"; print_int 42; print_char ' '; print_float 1.; print_newline ();
  print_endline (string_of_int (-42));
  print_endline (string_of_float 1.); print_endline (string_of_float (-0.));
  print_endline (string_of_float nan); print_endline (string_of_float (float_of_string "inf"));
  print_endline (string_of_float (float_of_string "-inf")); print_endline (string_of_float 1.5);
  print_endline (string_of_float 1e20);
  say true; say false;
  print_int (int_of_string "0xff"); print_newline ();
  print_endline (try failwith "boom" with Failure s -> s);
  print_endline (try invalid_arg "bad" with Invalid_argument s -> s);
  print_int (fst (3, 4)); print_int (snd (3, 4)); print_newline ();
  print_int (apply abs (-5)); print_newline ();
  print_int (apply2 min 3 7); print_int (apply2 max 3 7); print_newline ();
  print_endline (min "z" "a"); print_endline (max "z" "a");
  print_endline (string_of_float (min nan 1.));
  print_endline (string_of_float (min 1. nan));
  print_endline (string_of_float (max nan 1.));
  print_endline (string_of_float (max 1. nan));
  say (max_int > 0); say (min_int < 0); say (max_int + 1 = min_int);
  say (abs min_int = min_int);
  say (try raise Exit with Exit -> true);
  say (let e = Exit in e == Exit);
  ignore (apply ignore 9);
  let xs = apply2 (@) [1; 2] [3] in
  (match xs with [a; b; c] -> print_int a; print_int b; print_int c | _ -> ());
  print_newline ();
  print_endline (apply string_of_float 1.5);
  print_endline (apply string_of_bool true);
  print_endline (apply string_of_int 9);
  print_int (apply int_of_string "12"); print_newline ();
  print_int (apply fst (8, 9)); print_int (apply snd (8, 9)); print_newline ();
  apply print_string "higher:"; apply print_char '!'; apply print_int 7;
  apply print_float 2.; apply print_newline (); apply print_endline "done";
  print_endline (try apply failwith "higher failure" with Failure s -> s);
  print_endline (try apply invalid_arg "higher invalid" with Invalid_argument s -> s)

let () =
  print_endline (string_of_bool (min false true));
  print_int (snd (min (1, 2) (1, 3))); print_newline ();
  print_endline (string_of_float (fst (min (nan, 1) (1., 2))));
  (match min [1; 2] [1; 3] with [_; x] -> print_int x | _ -> ());
  print_newline ();
  (match min [] [1] with [] -> print_endline "empty" | _ -> ())

let option_checks a b =
  say (min (Sys.opaque_identity a) b == a);
  say (min (Sys.opaque_identity b) a == a);
  say (max (Sys.opaque_identity a) b == b);
  say (max (Sys.opaque_identity b) a == b)
let poly_name = function `AA -> "AA" | `Z -> "Z"
let poly_payload = function `AA x -> x | `Z x -> x
let () =
  option_checks None (Some 1);
  option_checks None (Some ());
  option_checks None (Some None);
  option_checks (Some None) (Some (Some 1));
  option_checks (Some None) (Some (Some None));
  option_checks None (Some (Some None));
  print_endline (poly_name (min (Sys.opaque_identity `AA) `Z));
  print_endline (poly_name (min (Sys.opaque_identity `Z) `AA));
  print_endline (poly_name (max (Sys.opaque_identity `AA) `Z));
  print_endline (poly_name (max (Sys.opaque_identity `Z) `AA));
  print_int (poly_payload (min (Sys.opaque_identity (`AA 1)) (`Z 2))); print_newline ();
  print_int (poly_payload (min (Sys.opaque_identity (`Z 2)) (`AA 1))); print_newline ();
  print_int (poly_payload (max (Sys.opaque_identity (`AA 1)) (`Z 2))); print_newline ();
  print_int (poly_payload (max (Sys.opaque_identity (`Z 2)) (`AA 1))); print_newline ();
  say (min (Sys.opaque_identity `AA) (`Z 1) == `AA);
  say (min (Sys.opaque_identity (`Z 1)) `AA == `AA);
  print_endline "\255"
let () =
  say (max (Sys.opaque_identity `AA) (`Z 1) == `AA);
  say (max (Sys.opaque_identity (`Z 1)) `AA == `AA);
  say (min (Sys.opaque_identity `Long_constructor) `AA == `Long_constructor);
  say (min (Sys.opaque_identity `AA) `Long_constructor == `Long_constructor);
  say (max (Sys.opaque_identity `Long_constructor) `AA == `AA);
  say (max (Sys.opaque_identity `AA) `Long_constructor == `AA)

let () =
  let f x = x + 1 in
  let g x = x + 2 in
  option_checks (Sys.opaque_identity None) (Some f);
  option_checks (Sys.opaque_identity (Some None)) (Some (Some f));
  option_checks (Sys.opaque_identity (Some (Some None))) (Some (Some (Some f)));
  let reached op a b =
    try print_int ((op (Sys.opaque_identity a) b) 0)
    with Invalid_argument s -> print_endline s
  in
  reached min f g; reached min g f; reached max f g; reached max g f;
  reached min f f; reached max f f
