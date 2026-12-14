(* SPDX-License-Identifier: MIT *)
module C = Belt.Id.MakeComparable(struct type t = int let cmp = compare end)
module H = Belt.Id.MakeHashable(struct type t = int let hash x = x let eq = (=) end)
let () =
  let a = Belt.List.toArray (Belt.List.map [3; 1; 2] (fun x -> x + 1)) in
  Belt.SortArray.stableSortInPlaceBy a compare;
  Array.iter print_int a; print_newline ();
  assert (Belt.List.sort [3; 1; 2] compare = [1; 2; 3]);
  assert (Belt.Array.keep a (fun x -> x > 2) = [|3;4|]);
  assert (Belt.Array.slice a ~offset:1 ~len:2 = [|3;4|]);
  assert (Belt.Option.isNone None);
  assert (Belt.Option.getUnsafe (Some ()) = ());
  assert (Belt.Option.getUnsafe (Some None) = None);
  assert (Belt.Option.getUnsafe (Some (Some 1)) = Some 1);
  assert (Belt.Int.fromString "12x" = Some 12);
  assert (Belt.Float.fromString "1.5x" = Some 1.5);
  assert (Belt.Int.toFloat 2 = 2. && Belt.Float.fromInt 3 = 3.);
  assert (Belt.Id.getCmpInternal C.cmp 1 2 < 0 && Belt.Id.getHashInternal H.hash 4 = 4 && Belt.Id.getEqInternal H.eq 3 3);
  let n = ref 0 in
  Belt.Range.forEach 1 3500 (fun _ -> incr n);
  assert (!n = 3500 && Belt.Range.every 1 3500 (fun i -> i > 0));
  print_endline "belt_basic ok"
