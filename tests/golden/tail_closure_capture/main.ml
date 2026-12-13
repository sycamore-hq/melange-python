(* SPDX-License-Identifier: MIT *)
let rec collect n stop acc =
  if n = stop then acc else
  let local = n + 10 in
  let cell = ref n in
  let capture () =
    cell := !cell + 1;
    let nested () = n + local + !cell in
    nested ()
  in
  collect (n + 1) stop (capture :: acc)
let report = function
  | 11 -> print_endline "11" | 14 -> print_endline "14"
  | 17 -> print_endline "17" | 20 -> print_endline "20"
  | 23 -> print_endline "23" | 30008 -> print_endline "30008"
  | _ -> print_endline "FAIL"
let rec show = function
  | [] -> ()
  | f :: rest -> show rest; report (f ())
let () =
  show (collect 0 5 []);
  let all = collect 0 10000 [] in
  match all with
  | f :: _ -> report (f ())
  | [] -> print_endline "FAIL"
