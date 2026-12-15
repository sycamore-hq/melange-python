(* SPDX-License-Identifier: MIT *)
(* No upstream Belt.Option suite exists; see README.md. *)
module O = Belt.Option
let recursion_limit () : int = [%py.raw "__import__('sys').getrecursionlimit()"]
let () = assert (recursion_limit () = 1000)
let suites : Mt.pair_suites ref = ref []
let test_id = ref 0
let eq loc x y = Mt.eq_suites loc x y ~test_id ~suites
let absent _ = failwith "callback called on absent option"

let payload x =
  eq "getExn payload" (O.getExn (Some x)) x;
  eq "getUnsafe payload" (O.getUnsafe (Some x)) x;
  eq "isSome payload" (O.isSome (Some x)) true;
  eq "isNone payload" (O.isNone (Some x)) false;
  eq "orElse payload" (O.orElse (Some x) None) (Some x);
  List.iter (fun map ->
    eq "map absent" (map None absent) None;
    eq "map payload" (map (Some x) (fun v -> v)) (Some x)
  ) [O.map; O.mapU];
  List.iter (fun flat ->
    eq "flatMap absent" (flat None absent) None;
    eq "flatMap payload" (flat (Some x) (fun v -> Some v)) (Some x);
    eq "flatMap erase" (flat (Some x) (fun _ -> None)) None
  ) [O.flatMap; O.flatMapU];
  List.iter (fun map ->
    (* Distinguish fallback from the mapped result even for unit payloads. *)
    eq "mapWithDefault absent" (map None None absent) None;
    eq "mapWithDefault payload" (map (Some x) None (fun v -> Some v)) (Some x)
  ) [O.mapWithDefault; O.mapWithDefaultU];
  List.iter (fun keep ->
    eq "keep absent" (keep None absent) None;
    eq "keep true" (keep (Some x) (fun _ -> true)) (Some x);
    eq "keep false" (keep (Some x) (fun _ -> false)) None
  ) [O.keep; O.keepU];
  List.iter (fun each ->
    let seen = ref [] in
    each None absent;
    each (Some x) (fun v -> seen := v :: !seen);
    eq "forEach payload once" !seen [x]
  ) [O.forEach; O.forEachU]

let () =
  payload 7; payload (); payload None; payload (Some 7);
  payload (Some None); payload (Some (Some 7));
  eq "isSome None" (O.isSome None) false;
  eq "isNone None" (O.isNone None) true;
  eq "getExn None is Not_found"
    (try ignore (O.getExn None); false with Not_found -> true | _ -> false) true;
  (* A unit has only one value, so use distinct nested-option fallbacks to
     test its preservation. Every present default probe must discriminate. *)
  eq "getWithDefault present" (O.getWithDefault (Some 7) 42) 7;
  eq "getWithDefault nested None" (O.getWithDefault (Some None) (Some 1)) None;
  eq "getWithDefault nested Some" (O.getWithDefault (Some (Some 1)) None) (Some 1);
  eq "getWithDefault deeper None"
    (O.getWithDefault (Some (Some None)) (Some (Some 1))) (Some None);
  eq "getWithDefault deeper Some"
    (O.getWithDefault (Some (Some (Some 1))) None) (Some (Some 1));
  eq "getWithDefault nested unit" (O.getWithDefault (Some (Some ())) None) (Some ());
  eq "orElse nested None wins" (O.orElse (Some None) (Some (Some 1))) (Some None);
  eq "orElse nested Some wins" (O.orElse (Some (Some 1)) (Some None)) (Some (Some 1));
  eq "getWithDefault None" (O.getWithDefault None 42) 42;
  eq "orElse None None" (O.orElse None None) None;
  eq "orElse None Some" (O.orElse None (Some 2)) (Some 2);
  eq "orElse first wins" (O.orElse (Some 1) (Some 2)) (Some 1);
  List.iter (fun equal ->
    eq "eq None None" (equal None None (fun _ _ -> failwith "eq callback")) true;
    eq "eq None Some" (equal None (Some 1) (fun _ _ -> failwith "eq callback")) false;
    eq "eq Some None" (equal (Some 1) None (fun _ _ -> failwith "eq callback")) false;
    eq "eq callback true" (equal (Some 3) (Some 15) (fun a b -> a mod 12 = b mod 12)) true;
    eq "eq callback false" (equal (Some 3) (Some 4) (=)) false
  ) [O.eq; O.eqU];
  List.iter (fun cmp ->
    eq "cmp absent" (cmp None None (fun _ _ -> failwith "cmp callback")) 0;
    eq "cmp absent present" (cmp None (Some 1) (fun _ _ -> failwith "cmp callback")) (-1);
    eq "cmp present absent" (cmp (Some 1) None (fun _ _ -> failwith "cmp callback")) 1;
    eq "cmp callback result" (cmp (Some 3) (Some 7) (fun a b -> a - b)) (-4);
    eq "cmp equal" (cmp (Some 3) (Some 3) compare) 0;
    eq "cmp greater" (cmp (Some 7) (Some 3) compare) 1
  ) [O.cmp; O.cmpU];
  eq "eq nested" (O.eq (Some None) (Some None) (=)) true;
  eq "eqU nested" (O.eqU (Some None) (Some None) (=)) true;
  eq "eq unit" (O.eq (Some ()) None (=)) false;
  eq "eqU unit" (O.eqU (Some ()) None (=)) false;
  eq "cmp nested" (O.cmp (Some None) (Some (Some 1)) compare) (-1);
  eq "cmpU nested" (O.cmpU (Some None) (Some (Some 1)) compare) (-1);
  (* Transform payload types as well as preserving them. *)
  eq "map nested None" (O.map (Some 1) (fun _ -> None)) (Some None);
  eq "mapU unit" (O.mapU (Some 1) (fun _ -> ())) (Some ());
  eq "flatMap unwrap nested" (O.flatMap (Some (Some 3)) (fun x -> x)) (Some 3);
  eq "flatMapU unwrap nested None" (O.flatMapU (Some None) (fun x -> x)) None;
  eq "mapWithDefault transform" (O.mapWithDefault (Some 2) "absent" string_of_int) "2";
  eq "mapWithDefaultU transform" (O.mapWithDefaultU (Some 3) "absent" string_of_int) "3"

let () = Mt.from_pair_suites __MODULE__ !suites
let () = assert (recursion_limit () = 1000)
