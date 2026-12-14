(* Copyright (C) 2026 Nathan Sculli
   SPDX-License-Identifier: MIT *)
open Melangelib
module C = Lam_compile_python

let int n = Lam.const (Lam.Constant.Const_int {i=Int32.of_int n;comment=None})
let str s = Lam.const (Lam.Constant.Const_string {s;unicode=false})
let prim primitive args = Lam.prim ~primitive ~args ~loc:Location.none
let log value = prim (Lam_primitive.Pccall {prim_name="caml_print_endline"}) [value]
let seq = Lam.seq

(* Companion to golden/match_exits: the pinned Melange frontend does not run
   OCaml Simplif's local-exception conversion. Force the cross-loop static exit
   here, including work both after the raise and after the enclosing while. *)
let fixture ~nested =
  let i = Ident.create_local "iteration" and j = Ident.create_local "inner" in
  let value = Ident.create_local "value" and payload = Ident.create_local "payload" in
  let exit = Lam.staticraise 775
      [prim Pmulint [Lam.mutvar i;int 10];str "payload"] in
  let iteration =
    seq (Lam.if_ (prim (Pintcomp Ceq) [Lam.mutvar i;int 3]) exit (int 0))
      (log (str "visit")) in
  let iteration = if nested then
      Lam.for_ j (int 0) (int 1) Asttypes.Upto iteration else iteration in
  let loop = Lam.while_ (prim (Pintcomp Clt) [Lam.mutvar i;int 5])
      (seq (Lam.assign i (prim Paddint [Lam.mutvar i;int 1])) iteration) in
  let catch = Lam.staticcatch (seq loop (log (str "skipped")))
      (775,[value;payload]) (seq (log (Lam.if_ (prim (Pintcomp Ceq) [Lam.var value;int 30])
        (str "30") (str "WRONG value"))) (log (Lam.var payload))) in
  Lam.mutlet i (int 0) (seq catch (log (Lam.if_ (prim (Pintcomp Ceq) [Lam.mutvar i;int 3])
    (str "3") (str "WRONG iteration"))))

let execute ~nested expected =
  let body = fixture ~nested in
  (* Assert the input shape independently of Python output. *)
  (match body with
  | Lam.Lmutlet (_, _, Lam.Lsequence
      (Lam.Lstaticcatch (Lam.Lsequence (Lam.Lwhile _, _), (775,[_;_]), _), _)) -> ()
  | _ -> failwith "companion fixture must catch outside while");
  let fn = Lam.function_ ~arity:0 ~params:[] ~body
      ~attr:Lambda.default_function_attribute in
  let ctx = C.create_context () in
  let setup, expr = C.lower_expr ctx fn in
  let program = setup @ [Py.Expr (Py.Call (expr, []))]
      |> Py_pass_scope.apply |> Py_pass_tco.apply in
  let path = Filename.temp_file "melpy_static_loop_exit_" ".py" in
  let output = Filename.temp_file "melpy_static_loop_exit_" ".stdout" in
  Fun.protect ~finally:(fun () -> Sys.remove path; Sys.remove output) (fun () ->
    Py_dump.write path program;
    if Sys.command ("python3 " ^ Filename.quote path ^ " > " ^ Filename.quote output) <> 0
    then failwith "static loop exit Python execution failed";
    let ic = open_in output in
    let actual = really_input_string ic (in_channel_length ic) in
    close_in ic;
    if actual <> expected then
      failwith (Printf.sprintf "static loop exit stdout: expected %S, got %S" expected actual))

let () =
  execute ~nested:false "visit\nvisit\n30\npayload\n3\n";
  execute ~nested:true "visit\nvisit\nvisit\nvisit\n30\npayload\n3\n";
  print_endline "Cross-while and nested while/for static exit companion fixtures passed"
