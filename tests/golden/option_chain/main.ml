(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let bind value f = match value with None -> None | Some x -> f x
let map f value = bind value (fun x -> Some (f x))
let or_else value fallback = match value with None -> fallback () | Some _ -> value
let pipeline first second input = bind (first input) second
let positive n = if n > 0 then Some n else None
let half n = if n mod 2 = 0 then Some (n / 2) else None
let show_int = function None -> "None" | Some n -> "Some " ^ string_of_int n
let report label value = print_endline (label ^ "=" ^ show_int value)
let nested = function
  | None -> "None" | Some None -> "Some None"
  | Some (Some n) -> "Some (Some " ^ string_of_int n ^ ")"
let () =
  report "positive half" (pipeline positive half (opaque 12));
  report "negative stops" (pipeline positive half (opaque (-2)));
  report "odd stops" (pipeline positive half (opaque 3));
  report "mapped" (map (fun n -> n * 3) (pipeline positive half 8));
  let fallbacks = ref 0 in
  let fallback () = incr fallbacks; Some 99 in
  report "fallback" (or_else (half 3) fallback);
  report "kept" (or_else (half 8) fallback);
  print_endline ("fallback calls=" ^ string_of_int !fallbacks);
  let text = pipeline (fun n -> map string_of_int (positive n))
    (fun s -> Some (s ^ "!")) (opaque 7) in
  print_endline (match text with None -> "text=None" | Some s -> "text=" ^ s);
  print_endline (match opaque None with None -> "unit=None" | Some () -> "unit=Some ()");
  print_endline (match opaque (Some ()) with None -> "unit=None" | Some () -> "unit=Some ()");
  print_endline (nested (opaque None));
  print_endline (nested (opaque (Some None)));
  print_endline (nested (opaque (Some (Some 5))));
  report "min absent" (min (opaque None) (opaque (Some 3)));
  report "max absent" (max (opaque None) (opaque (Some 3)));
  report "min present" (min (opaque (Some 8)) (opaque (Some 3)));
  report "max present" (max (opaque (Some 8)) (opaque (Some 3)))
