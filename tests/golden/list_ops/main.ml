(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let rec rev_into acc = function [] -> acc | x :: xs -> rev_into (x :: acc) xs
let reverse xs = rev_into [] xs
let map f xs =
  let rec loop acc = function [] -> reverse acc | x :: rest -> loop (f x :: acc) rest in
  loop [] xs
let filter p xs =
  let rec loop acc = function
    | [] -> reverse acc | x :: rest -> loop (if p x then x :: acc else acc) rest in
  loop [] xs
let rec fold f acc = function [] -> acc | x :: xs -> fold f (f acc x) xs
let partition p xs =
  let rec loop yes no = function
    | [] -> reverse yes, reverse no
    | x :: rest -> if p x then loop (x :: yes) no rest else loop yes (x :: no) rest in
  loop [] [] xs
let zip xs ys =
  let rec loop acc xs ys = match xs, ys with
    | x :: xs, y :: ys -> loop ((x, y) :: acc) xs ys
    | _, _ -> reverse acc in
  loop [] xs ys
let flatten xss = reverse (fold (fun acc xs -> rev_into acc xs) [] xss)
let show xs =
  let _, text = fold (fun (sep, text) n -> ",", text ^ sep ^ string_of_int n) ("", "") xs in
  "[" ^ text ^ "]"
let report label xs = print_endline (label ^ "=" ^ show xs)
let () =
  let xs = opaque [1; 2; 3; 4; 5; 6] in
  report "map squares" (map (fun n -> n * n) xs);
  report "filter odd" (filter (fun n -> n mod 2 = 1) xs);
  print_endline ("fold sum=" ^ string_of_int (fold ( + ) 0 xs));
  report "reverse" (reverse xs);
  let small, large = partition (fun n -> n <= 3) xs in
  report "partition small" small; report "partition large" large;
  report "append" (small @ large @ [7]);
  report "zip differences" (map (fun (x, y) -> y - x) (zip xs [10; 20; 30]));
  report "flatten" (flatten [[]; small; []; large; [7; 8]]);
  report "empty map" (map (fun n -> n + 1) []);
  report "empty zip" (map fst (zip [] xs));
  report "empty flatten" (flatten [[]; []])
