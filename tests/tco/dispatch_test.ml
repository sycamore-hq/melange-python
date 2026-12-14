(* SPDX-License-Identifier: MIT *)
open Melangelib
module C = Lam_compile_python
let id = Ident.create_local
let int n = Lam.const (Lam.Constant.Const_int {i=Int32.of_int n;comment=None})
let prim primitive args = Lam.prim ~primitive ~args ~loc:Location.none
let call target args = Lam.apply (Lam.var target) args
  {ap_loc=Location.none; ap_inlined=Lambda.Default_inline; ap_status=Lam.App_infer_full}
let fn params body = Lam.function_ ~arity:(List.length params) ~params ~body
  ~attr:Lambda.default_function_attribute

let run ~static =
  let f = id "zero" and g = id "one" and x = id "x" and count = id "count" in
  let next = call g [Lam.mutvar count] in
  let next = if static then Lam.staticcatch
    (Lam.staticraise 819 []) (819, []) next else next in
  let bindings = [
    f, fn [] (Lam.seq (Lam.assign count (prim Psubint [Lam.mutvar count;int 1])) next);
    g, fn [x] (Lam.if_ (prim (Pintcomp Ceq) [Lam.var x;int 0]) (int 42) (call f []))] in
  let groups = Py_tco_groups.classify ~exports:[] [Lam_group.Recursive bindings] in
  assert (List.length groups = 1 && Py_tco_groups.eligible (List.hd groups));
  let ctx = C.create_context () in
  ctx.mutual_members <- [f;g];
  let setup, entry = C.lower_expr ctx (fn []
    (Lam.mutlet count (int 50000) (Lam.letrec bindings (call f [])))) in
  let mutual = [[C.binding_name ctx f;C.binding_name ctx g]] in
  let program = setup @ [Py.Assign ("run", entry)]
    |> Py_pass_tco.apply ~mutual ~recursive:ctx.recursive_functions
    |> Py_pass_scope.apply in
  let path = Filename.temp_file "melpy_mutual_" ".py" in
  Fun.protect ~finally:(fun () -> Sys.remove path) (fun () ->
    Py_dump.write path (program @ [Py.RawStmt
      ["import sys"; "limit = sys.getrecursionlimit()"; "assert run() == 42"; "assert sys.getrecursionlimit() == limit"]]);
    if Sys.command ("python3 " ^ Filename.quote path) <> 0 then
      failwith "zero/one-arity mutual dispatch failed")
let () =
  run ~static:false;
  run ~static:true;
  print_endline "Mutual dispatch zero/one-arity and static-exit execution: OK"
