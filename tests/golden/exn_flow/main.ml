(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
exception Stop
exception Pair of string * int
exception Detail of { operation : string; code : int }
let leaf exn = raise exn
let middle exn = 1 + leaf exn
let outer exn = 2 + middle exn
let describe = function
  | Stop -> "Stop" | Pair (s, n) -> s ^ ":" ^ string_of_int n
  | Detail { operation; code } -> operation ^ ":" ^ string_of_int code
  | Not_found -> "Not_found" | Failure s -> "Failure:" ^ s
  | Invalid_argument s -> "Invalid_argument:" ^ s
  | Division_by_zero -> "Division_by_zero" | Stdlib.Exit -> "Exit"
  | _ -> "unexpected"
let recover label f =
  let value = try f () with exn -> print_endline (label ^ ":" ^ describe exn); 40 in
  print_endline ("recovered=" ^ string_of_int (value + 2))
let () =
  recover "nullary" (fun () -> outer (opaque Stop));
  recover "tuple" (fun () -> outer (opaque (Pair ("read", 7))));
  recover "record" (fun () -> outer (opaque (Detail { operation = "write"; code = 9 })));
  recover "lookup" (fun () -> outer Not_found);
  recover "failure" (fun () -> failwith "broken");
  recover "argument" (fun () -> invalid_arg "negative");
  recover "divide" (fun () -> opaque 12 / opaque 0);
  recover "exit" (fun () -> outer Stdlib.Exit);
  let original = opaque (Pair ("identity", 11)) in
  (try
     (try ignore (outer original) with
      | Stop -> print_endline "wrong handler"
      | exn -> print_endline ("inner same=" ^ string_of_bool (exn == original)); raise exn)
   with exn -> print_endline ("outer same=" ^ string_of_bool (exn == original)));
  let answer = try
    let n = try outer Stop with Stop -> 6 in
    n * 7
  with _ -> -1 in
  print_endline ("nested recovery=" ^ string_of_int answer)
