(* SPDX-License-Identifier: MIT *)
let check name ok = if not ok then failwith name else print_endline name
module H = Hashtbl.Make(struct type t = int let equal = Int.equal let hash _ = 0 end)
module HS = Hashtbl.MakeSeeded(struct type t = int let equal = Int.equal let seeded_hash _ _ = 0 end)
module M = Map.Make(Int)
module S = Set.Make(Int)
module LM = MoreLabels.Map.Make(Int)
module LS = MoreLabels.Set.Make(Int)
let () =
  let h = Hashtbl.create ~random:false 1 in
  Hashtbl.add h 1 10; Hashtbl.add h 1 20; Hashtbl.add h 2 30;
  check "hashtbl shadow" (Hashtbl.find_all h 1 = [20;10] && Hashtbl.length h = 3);
  Hashtbl.replace h 1 40; Hashtbl.remove h 1;
  check "hashtbl replace/remove" (Hashtbl.find h 1 = 10 && Hashtbl.find_opt h 3 = None && Hashtbl.mem h 2);
  let sum = ref 0 in Hashtbl.iter (fun _ v -> sum := !sum+v) h;
  check "hashtbl iter/fold" (!sum = 40 && Hashtbl.fold (fun _ v a -> v+a) h 0 = 40);
  let c = Hashtbl.copy h in Hashtbl.filter_map_inplace (fun k v -> if k=1 then None else Some (v+1)) c;
  check "hashtbl filter/copy/seq/stats" (Hashtbl.find c 2 = 31 && Hashtbl.length (Hashtbl.of_seq (Hashtbl.to_seq h)) = 2 && (Hashtbl.stats h).num_bindings = 2);
  Hashtbl.clear c; check "hashtbl clear" (Hashtbl.length c = 0); Hashtbl.reset h;
  check "hashtbl reset" (Hashtbl.length h = 0); Hashtbl.randomize ();
  let h = H.create 1 in for i=0 to 30 do H.add h i (i+1) done;
  H.replace h 1 90; H.remove h 2;
  check "hashtbl functor collisions" (H.find h 1=90 && H.find_opt h 2=None && H.length h=30 && List.length (List.of_seq (H.to_seq h))=30);
  let h = HS.create ~random:false 1 in HS.add h 1 2; HS.add h 1 3;
  check "hashtbl seeded collisions" (HS.find_all h 1=[3;2] && HS.fold (fun _ v a -> a+v) h 0=5);
  let m = M.add 2 20 (M.singleton 1 10) |> M.update 3 (fun _ -> Some 30) in
  check "map basic" (M.is_empty M.empty && M.cardinal m=3 && M.mem 2 m && M.find_opt 4 m=None && M.min_binding m=(1,10) && M.max_binding m=(3,30));
  let a, v, b = M.split 2 m in
  check "map split/filter/remove/fold" (v=Some 20 && M.cardinal a=1 && M.cardinal b=1 && M.fold (fun _ v a -> a+v) m 0=60 && M.cardinal (M.filter (fun k _ -> k>1) m)=2 && M.cardinal (M.remove 1 m)=2);
  let m2 = M.of_seq (M.to_seq m) in
  check "map merge/union/equal/compare" (M.equal Int.equal m m2 && M.compare Int.compare m m2=0 && M.equal Int.equal (M.union (fun _ x y -> Some (x+y)) m m) (M.map (fun x -> x*2) m) && M.equal Int.equal (M.merge (fun _ x _ -> x) m m) m);
  let s = S.of_list [3;1;2;2] in
  let a, v, b = S.split 2 s in
  check "set basics" (S.is_empty S.empty && S.elements s=[1;2;3] && S.cardinal s=3 && S.mem 2 s && S.min_elt s=1 && S.max_elt s=3 && v && S.elements a=[1] && S.elements b=[3]);
  check "set algebra" (S.equal (S.union a b) (S.remove 2 s) && S.equal (S.inter s a) a && S.equal (S.diff s a) (S.add 2 b) && S.subset a s && S.disjoint a b && S.fold (+) s 0=6 && S.elements (S.filter (fun x -> x>1) s)=[2;3] && S.compare s (S.of_seq (S.to_seq s))=0);
  let q=Queue.create () in Queue.add 1 q; Queue.push 2 q;
  let c=Queue.copy q in
  check "queue basic" (Queue.peek q=1 && Queue.peek_opt q=Some 1 && Queue.length q=2 && Queue.take q=1 && Queue.take_opt q=Some 2 && Queue.take_opt q=None && Queue.is_empty q);
  check "queue empty" (try ignore (Queue.take q); false with Queue.Empty -> true);
  Queue.transfer c q; let sum=ref 0 in Queue.iter (fun x -> sum:= !sum+x) q;
  check "queue transfer/iter/fold/seq" (Queue.is_empty c && !sum=3 && Queue.fold (+) 0 q=3 && List.of_seq (Queue.to_seq (Queue.of_seq (Queue.to_seq q)))=[1;2]);
  Queue.clear q; check "queue clear" (Queue.is_empty q);
  let s=Stack.create () in Stack.push 1 s; Stack.push 2 s; let c=Stack.copy s in
  check "stack basic" (Stack.top s=2 && Stack.top_opt s=Some 2 && Stack.length s=2 && Stack.pop s=2 && Stack.pop_opt s=Some 1 && Stack.pop_opt s=None && Stack.is_empty s);
  check "stack empty" (try ignore (Stack.top s); false with Stack.Empty -> true);
  let sum=ref 0 in Stack.iter (fun x -> sum:= !sum+x) c;
  check "stack iter/fold/seq" (!sum=3 && Stack.fold (+) 0 c=3 && List.of_seq (Stack.to_seq (Stack.of_seq (Stack.to_seq c)))=[1;2]);
  Stack.clear c; check "stack clear" (Stack.is_empty c);
  let h=MoreLabels.Hashtbl.create 1 in MoreLabels.Hashtbl.add h ~key:1 ~data:2;
  check "morelabels" (MoreLabels.Hashtbl.fold ~f:(fun ~key:_ ~data:v a -> v+a) h ~init:0=2 && LM.cardinal (LM.add ~key:1 ~data:2 LM.empty)=1 && LS.cardinal (LS.add 1 LS.empty)=1);
  List.iter (fun seed ->
    Random.full_init seed;
    let s=Random.get_state () in
    for _=1 to 5 do
      let b=Random.State.bits s in let i=Random.State.int s 100003 in
      let i32=Random.State.int32 s 1000003l in let i64=Random.State.int64 s 1000000000003L in
      let f=Random.State.float s 1. in let p=Random.State.bool s in
      print_int b; print_char ' '; print_int i; print_char ' '; print_string (Int32.to_string i32); print_char ' '; print_string (Int64.to_string i64); print_char ' '; print_string (Int64.to_string (Int64.bits_of_float f)); print_char ' '; print_endline (Bool.to_string p)
    done;
    let c=Random.State.copy s in check "random copy" (Random.State.bits64 s=Random.State.bits64 c);
    let a=Random.State.split s and b=Random.State.split c in check "random split" (Random.State.bits64 a=Random.State.bits64 b)
  ) [[|1;2;3|];[||];[|0|];[|-1;-2147483648;2147483647|]];
  check "domain identity" (Domain.self_index ()=0 && Domain.is_main_domain () && Domain.self ()=Domain.self ());
  let k=Domain.DLS.new_key (fun () -> 7) in check "domain dls" (Domain.DLS.get k=7); Domain.DLS.set k 9; check "domain set" (Domain.DLS.get k=9);
  Domain.before_first_spawn (fun () -> failwith "unexpected spawn");
  let m=Mutex.create () in check "mutex protect" (Mutex.protect m (fun () -> 42)=42);
  (try Mutex.protect m (fun () -> failwith "protected") with Failure _ -> ());
  check "mutex exception unlock" (Mutex.try_lock m); Mutex.unlock m;
  Domain.at_exit (fun () -> print_endline "domain exit")
