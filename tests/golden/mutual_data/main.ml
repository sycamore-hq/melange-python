(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type tree = Leaf of int | Branch of { label : string; children : forest }
and forest = Empty | Trees of tree * forest
let rec total = function
  | Leaf n -> n | Branch { children; _ } -> forest_total children
and forest_total = function
  | Empty -> 0 | Trees (tree, rest) -> total tree + forest_total rest
let rec render = function
  | Leaf n -> string_of_int n
  | Branch { label; children } -> label ^ "[" ^ render_forest children ^ "]"
and render_forest = function
  | Empty -> "" | Trees (tree, Empty) -> render tree
  | Trees (tree, rest) -> render tree ^ "," ^ render_forest rest
let rec depth = function
  | Leaf _ -> 1 | Branch { children; _ } -> 1 + forest_depth children
and forest_depth = function
  | Empty -> 0 | Trees (tree, rest) -> max (depth tree) (forest_depth rest)
let rec grow n =
  if n = 0 then Leaf 1 else Branch { label = "level"; children = grow_children (n - 1) }
and grow_children n = Trees (Leaf n, Trees (grow n, Empty))
let report tree =
  print_endline (render tree);
  print_endline ("sum=" ^ string_of_int (total tree) ^ ", depth=" ^ string_of_int (depth tree))
let () =
  report (opaque (Leaf 8));
  report (opaque (Branch { label = "empty"; children = Empty }));
  report (opaque (Branch { label = "root"; children = Trees (Leaf 3,
    Trees (Branch { label = "pair"; children = Trees (Leaf 5, Trees (Leaf (-2), Empty)) }, Empty)) }));
  report (grow (opaque 6))
