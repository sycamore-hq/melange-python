(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type t = A of int * int | B of int * int | C
let pair = function A (x,y) | B (y,x) -> x - y | C -> 0
let guarded = function
  | A (x,_) when x > 10 -> "large"
  | A _ -> "small"
  | _ -> "other"
let either = function
  | (A (x,_) | B (x,_)) when x > 10 -> "large"
  | _ -> "fallback"
let rec recursive n value =
  match value with
  | (A (x,y) | B (y,x)) when
      (if n > 0 then recursive (n-1) (opaque (A (1,2))) = 3 else true) -> x+y
  | _ -> 0
let loops value =
  let ticks = ref 0 in
  let result = match value with
  | (A (x,_) | B (x,_)) when
      (while !ticks < 2 do
        for i = 0 to 1 do
          (* Keep an or-pattern and a failed guard inside the while. *)
          let v = opaque (if i = 0 then A (x,i) else B (i,x)) in
          (match v with
           | (A (a,_b) | B (_b,a)) when a > 20 -> print_endline "unexpected"
           | A _ | B _ -> ticks := !ticks + 1
           | C -> ());
        done
      done; false) -> "unexpected"
  | A _ | B _ -> "loop fallback"
  | C -> "empty" in
  print_endline result;
  print_endline (if !ticks = 2 then "two ticks" else "FAIL")
let () =
  print_endline (if pair (opaque (A (7,2))) = 5 then "binding A" else "FAIL");
  print_endline (if pair (opaque (B (2,7))) = 5 then "binding B" else "FAIL");
  print_endline (guarded (opaque (A (2,0))));
  print_endline (either (opaque (B (2,0))));
  loops (opaque (A (2,0)));
  print_endline (if recursive 3 (opaque (B (2,1))) = 3 then "recursive" else "FAIL");
  print_endline (match opaque (A (2,0)) with
    | (A (_x,_) | B (_x,_)) when (try opaque false with _ -> true) -> "unexpected"
    | A _ -> "try fallback" | _ -> "other")
let () =
  print_endline (match opaque (A (3,4)) with
    | (A (x,y) | B (y,x)) when
        (match opaque (B (y,x)) with
         | (A (a,b) | B (b,a)) when opaque (a = x) -> opaque (b = y)
         | _ -> false) -> "nested"
    | _ -> "FAIL")

(* Source early-exit behavior. Pinned Melange retains a dynamic exception here;
   tests/lowering/static_exits_test.ml forces the static cross-while shape. *)
let escape_while () =
  let exception Found of int in
  let i = ref 0 in
  let visits = ref 0 in
  let result =
    try
      while !i < 5 do
        i := !i + 1;
        if !i = 3 then raise_notrace (Found (!i * 10));
        visits := !visits + 1
      done;
      print_endline "unreachable";
      -1
    with Found value -> value
  in
  print_endline (if result = 30 then "escaped while" else "FAIL");
  print_endline (if !i = 3 then "stopped at three" else "FAIL");
  print_endline (if !visits = 2 then "skipped remaining work" else "FAIL")
let () = escape_while ()
