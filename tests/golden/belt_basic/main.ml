(* SPDX-License-Identifier: MIT *)
module C = Belt.Id.MakeComparable(struct type t = int let cmp = compare end)
module H = Belt.Id.MakeHashable(struct type t = int let hash x = x let eq = (=) end)
(* Exercise every helper family which allocates or mutates cons cells. *)
let check_mutable_lists () =
  let module L = Belt.List in
  let even x = x mod 2 = 0 in
  List.iter (fun xs ->
    assert (L.partition xs even = List.partition even xs))
    [[1;2]; [2;1]; [1;2;3;4]; [4;3;2;1]; [1;3]; [2;4]; []];
  assert (L.unzip [1,10; 2,20; 3,30] = ([1;2;3], [10;20;30]));
  assert (L.concat [1;2] [3;4] = [1;2;3;4]);
  assert (L.flatten [[]; [1;2]; []; [3;4]; []] = [1;2;3;4]);
  assert (L.concatMany [|[1;2]; []; [3;4]|] = [1;2;3;4]);
  assert (L.map [1;2;3] succ = [2;3;4]);
  assert (L.mapWithIndex [1;2;3] (+) = [1;3;5]);
  assert (L.zip [1;2;3] [10;20] = [1,10; 2,20]);
  assert (L.zipBy [1;2;3] [10;20] (+) = [11;22]);
  assert (L.make 3 7 = [7;7;7]);
  assert (L.makeBy 4 (fun x -> x) = [0;1;2;3]);
  assert (L.take [1;2;3] 2 = Some [1;2]);
  assert (L.take [1] 2 = None);
  assert (L.splitAt [1;2;3] 2 = Some ([1;2], [3]));
  assert (L.splitAt [1] 2 = None);
  assert (L.keep [1;2;3;4] even = [2;4]);
  assert (L.keepWithIndex [1;2;3;4] (fun _ i -> even i) = [1;3]);
  assert (L.keepMap [1;2;3;4] (fun x -> if even x then Some (x+10) else None) = [12;14]);
  let pairs = [1,10; 2,20; 3,30] in
  assert (L.removeAssoc pairs 2 (=) = [1,10; 3,30]);
  assert (L.removeAssoc pairs 9 (=) = pairs);
  assert (L.setAssoc pairs 2 99 (=) = [1,10; 2,99; 3,30]);
  assert (L.setAssoc pairs 9 99 (=) = (9,99)::pairs)

let check_undefined () =
  let module A = Belt.Array in
  let module O = Belt.Option in
  let values = [|None; Some None; Some (Some 1)|] in
  assert (A.getUndefined values 0 = Some None);
  assert (A.getUndefined values 1 = Some (Some None));
  assert (A.getUndefined values 2 = Some (Some (Some 1)));
  assert (A.getUndefined values (-1) = None && A.getUndefined values 3 = None);
  Array.iteri (fun i v ->
    assert (A.getUndefined values i = A.get values i);
    assert (O.getUnsafe (A.getUndefined values i) = v)) values;
  assert (A.getUndefined [|()|] 0 = Some ());
  assert (O.getUnsafe (A.getUndefined [|()|] 0) = ());
  let holes = A.makeUninitialized 3 in
  assert (A.getUndefined holes 0 = None && holes.(0) = None);
  assert (A.get holes 0 = Some None);
  holes.(0) <- None;
  holes.(1) <- Some 7;
  assert (A.getUndefined holes 0 = Some None);
  assert (A.getUndefined holes 1 = Some (Some 7));
  assert (A.getUndefined holes 2 = None);
  assert (A.getUndefined (A.copy holes) 2 = None);
  let unsafe = A.makeUninitializedUnsafe 2 in
  assert (A.getUndefined unsafe 0 = None);
  unsafe.(0) <- ();
  assert (A.getUndefined unsafe 0 = Some ());
  assert (A.getUndefined unsafe 1 = None)

type hole_holder = { slots : int option array; label : int; extra : int }
let relabel holder = { holder with label = 1 }

let check_hole_structure () =
  let mk () : int option array = Belt.Array.makeUninitialized 1 in
  let hole = mk () and explicit = [|None|] in
  assert (mk () = mk () && mk () = [|None|]);
  assert (not (hole <> explicit));
  assert (compare (mk ()) [|None|] = 0 && compare (mk ()) (mk ()) = 0);
  assert (hole <= explicit && hole >= explicit);
  assert (not (hole < explicit || hole > explicit));
  assert (Hashtbl.hash (mk ()) = Hashtbl.hash [|None|]);
  assert (Hashtbl.hash (mk ()) = Hashtbl.hash (mk ()));
  assert (Hashtbl.seeded_hash 42 hole = Hashtbl.seeded_hash 42 explicit);
  assert (Hashtbl.hash_param 2 2 hole = Hashtbl.hash_param 2 2 explicit);
  assert ([Some hole, [|hole|]] = [Some explicit, [|explicit|]]);
  assert (Hashtbl.hash [Some hole, [|hole|]] = Hashtbl.hash [Some explicit, [|explicit|]]);
  assert (Belt.Array.getUndefined hole 0 = None);
  assert (Belt.Array.getUndefined explicit 0 = Some None);
  (* min/max return an original array, preserving its host-slot distinction. *)
  assert (Belt.Array.getUndefined (min hole explicit) 0 = None);
  assert (Belt.Array.getUndefined (max explicit hole) 0 = Some None);
  List.iter (fun copied ->
    assert (copied = explicit && compare copied explicit = 0);
    assert (Hashtbl.hash copied = Hashtbl.hash explicit);
    assert (Belt.Array.getUndefined copied 0 = None))
    [Belt.Array.copy hole; Array.copy hole; Array.sub hole 0 1;
     Array.append hole [||]; Array.concat [hole]];
  let dst = [|Some 1|] in
  Array.blit hole 0 dst 0 1;
  assert (dst = explicit && Belt.Array.getUndefined dst 0 = None);
  let copied_record = relabel {slots=hole; label=0; extra=2} in
  let expected_record = {slots=explicit; label=1; extra=2} in
  assert (copied_record = expected_record);
  assert (Hashtbl.hash copied_record = Hashtbl.hash expected_record);
  assert (Belt.Array.getUndefined copied_record.slots 0 = None);
  assert (Array.to_list hole = [None]);
  assert (String.concat "," (Array.to_list (Array.map
    (fun x -> if Belt.Option.isNone x then "None" else "Some") hole)) = "None")

let () =
  check_hole_structure ();
  check_mutable_lists ();
  check_undefined ();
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
