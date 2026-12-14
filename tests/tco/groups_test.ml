(* SPDX-License-Identifier: MIT *)
open Melangelib
module T = Py_tco_groups
let id = Ident.create_local
let f = id "f" and g = id "g" and x = id "x"
let v = Lam.var
let fn body = Lam.function_ ~arity:1 ~params:[x] ~body
  ~attr:Lambda.default_function_attribute
let call_args target args = Lam.apply (v target) args
  {ap_loc = Location.none; ap_inlined = Lambda.Default_inline; ap_status = Lam.App_infer_full}
let call target = call_args target [v x]
let check label ok = if not ok then failwith label
let classify ?(exports=[]) ?(extra=[]) body =
  T.classify ~exports (Lam_group.Recursive [f, fn body; g, fn (call f)] :: extra)
let pair body = List.hd (classify body)
let () =
  check "tail pair" (T.eligible (pair (call g)));
  let variants = [
    Lam.if_ (v x) (call g) (call g);
    Lam.seq (v x) (call g);
    Lam.let_ Strict (id "local") (v x) (call g);
    Lam.prim ~primitive:Psequand ~args:[v x; call g] ~loc:Location.none;
    Lam.prim ~primitive:Psequor ~args:[v x; call g] ~loc:Location.none;
    Lam.staticcatch (Lam.staticraise 42 []) (42, []) (call g);
    Lam.stringswitch (v x) ["x", call g] (Some (call g))
  ] in
  List.iter (fun e -> check "tail context" (T.eligible (pair e))) variants;
  List.iter (fun e -> check "non-tail context"
    (List.mem T.Non_tail_call (pair e).reasons)) [
      Lam.seq (call g) (v x);
      Lam.let_ Strict (id "local") (call g) (v x);
      Lam.try_ (call g) (id "exn") (v x);
      Lam.staticraise 42 [call g]];
  check "partial" (List.mem T.Arity_mismatch (pair (call_args g [])).reasons);
  check "overapplied" (List.mem T.Arity_mismatch (pair (call_args g [v x; v x])).reasons);
  check "value" (List.mem T.Value_use (pair (v g)).reasons);
  check "capture" (List.mem T.Value_use (pair (fn (call g))).reasons);
  let group = List.hd (classify ~exports:[f] ~extra:[Lam_group.Nop (v g)] (call g)) in
  check "external values keep eligibility" (T.eligible group);
  check "wrapper flags" (List.for_all (fun (m:T.member) -> m.outside_direct_calls) group.members);
  let h = id "h" in
  let groups = T.classify ~exports:[] [Lam_group.Recursive
    [f, fn (call g); g, fn (call h); h, fn (call f)]] in
  check "three cycle" (List.length groups = 1 && T.eligible (List.hd groups));
  let groups = T.classify ~exports:[] [Lam_group.Recursive
    [f, fn (call g); g, fn (call f); h, fn (v x)]] in
  check "SCC partition" (List.length groups = 2);
  (* Each mutable adjacency vector must belong to exactly one vertex. *)
  let even = id "even" and odd = id "odd" and a = id "a" and b = id "b"
  and c = id "c" and helper = id "helper" in
  let names (group:T.group) = List.sort String.compare
    (List.map (fun (m:T.member) -> Ident.name m.id) group.members) in
  let disjoint a_body = T.classify ~exports:[] [Lam_group.Recursive [
    even, fn (call odd); odd, fn (call even); a, fn a_body;
    b, fn (call c); c, fn (call a); helper, fn (v x)]] in
  List.iter (fun (body, a_eligible) ->
    let groups = disjoint body in
    check "exact disjoint SCC membership"
      (List.sort compare (List.map names groups) = [["a"; "b"; "c"]; ["even"; "odd"]; ["helper"]]);
    check "independent even/odd eligibility"
      (T.eligible (List.find (fun g -> names g = ["even"; "odd"]) groups));
    check "other cycle eligibility"
      (T.eligible (List.find (fun g -> names g = ["a"; "b"; "c"]) groups) = a_eligible))
    [call b, true; Lam.seq (call b) (v x), false];
  let flags (group:T.group) = List.sort String.compare (List.filter_map
    (fun (m:T.member) -> if m.outside_direct_calls then Some (Ident.name m.id) else None)
    group.members) in
  List.iter (fun args ->
    let group = pair (call_args g args) in
    check "internal arity mismatch flag" (flags group = ["g"])) [[]; [v x; v x]];
  let group = List.hd (T.classify ~exports:[]
    [Lam_group.Recursive [f, fn (v g); g, v f]]) in
  check "non-function initializer flags both members" (flags group = ["f"; "g"]);
  let local body = T.classify ~exports:[] [Lam_group.Single (Strict, id "local",
    fn (Lam.letrec [even, fn (call odd); odd, fn (call even)] body))] in
  let group = List.hd (local (call even)) in
  check "local direct call is not a capture" (T.eligible group && flags group = []);
  let group = List.hd (local (fn (call even))) in
  check "nested closure captures local member" (T.eligible group && flags group = ["even"]);
  print_endline "TCO group unit tests: ok"
