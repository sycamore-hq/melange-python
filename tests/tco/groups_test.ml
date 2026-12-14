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
  print_endline "TCO group unit tests: ok"
