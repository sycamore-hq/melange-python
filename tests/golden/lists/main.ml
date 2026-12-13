(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let rec map f = function [] -> [] | h :: t -> f h :: map f t
let rec fold f acc = function [] -> acc | h :: t -> fold f (f acc h) t
let length xs = fold (fun n _ -> n + 1) 0 xs
let reverse xs = fold (fun acc x -> x :: acc) [] xs
let rec append a b = match a with [] -> b | h :: t -> h :: append t b
let shape = function [] -> 0 | [_] -> 1 | a :: b :: rest -> a + b + length rest
let check label b = print_endline (if b then label else "FAIL")
let () =
  let empty = opaque [] in
  let xs = opaque [1;2;3] in
  let ys = opaque 4 :: xs in
  check "empty" (length empty = 0);
  check "constant" (fold (fun a b -> a + b) 0 xs = 6);
  check "dynamic" (shape ys = 7);
  check "singleton" (shape (opaque [8]) = 1);
  check "empty-match" (shape empty = 0);
  check "map" (fold (fun a b -> a + b) 0 (map (fun x -> x * 2) xs) = 12);
  check "reverse" (shape (reverse xs) = 6);
  check "append" (length (append xs ys) = 7);
  check "nested" (fold (fun a b -> a + length b) 0 (opaque [ []; [1]; [2;3] ]) = 3);
  let pairs = opaque [ (Some 1, None); (None, Some ()) ] in
  check "options-tuples" (match pairs with
    | (Some 1, None) :: (None, Some ()) :: [] -> true | _ -> false)
