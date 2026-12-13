(* Copyright (C) 2026 Nathan Sculli
   SPDX-License-Identifier: MIT *)
open Melangelib
module C = Lam_compile_python
let ctx = C.create_context
let str s = Lam.const (Lam.Constant.Const_string { s; unicode = false })
let condition = Ident.create_local "condition"
let yes = Lam.var condition
let log args =
  Lam.prim ~primitive:(Lam_primitive.Pccall { prim_name = "log" })
    ~args ~loc:Location.none
let say s = log [str s]
let seq a b = Lam.seq a b
let branch t a b = Lam.if_ t a b
let check label ok = if not ok then failwith label
let lower k e = C.lower (ctx ()) k e
let value e = C.lower_expr (ctx ()) e

let () =
  let x = Ident.create_local "x" in
  let name = C.py_ident x in
  List.iter (fun kind ->
      let unused rhs = Lam.let_ kind x rhs (str "result") in
      check "unused pure binding" (lower C.Return (unused (str "dead")) =
                                   [Py.Return (Py.Str "result")]);
      check "unused effectful binding" (lower C.Return (unused (say "once")) =
        [Py.Expr (Py.Runtime ("print_endline", [Py.Str "once"]));
         Py.Return (Py.Str "result")]);
      check "used binding snapshots rhs" (lower C.Return
        (Lam.let_ kind x (say "once") (Lam.var x)) =
        [Py.Assign (name, Py.Runtime ("print_endline", [Py.Str "once"]));
         Py.Return (Py.Name name)]))
    [Lam_compat.Strict; Lam_compat.StrictOpt; Lam_compat.Alias];
  check "mutable binding" (lower C.Return
    (Lam.mutlet x (str "old") (seq (Lam.assign x (str "new")) (Lam.mutvar x))) =
    [Py.Assign (name, Py.Str "old"); Py.Assign (name, Py.Str "new");
     Py.Return (Py.Name name)]);
  let conditional = branch yes (str "yes") (str "no") in
  check "pure IfExp" (match value conditional with [], Py.IfExp _ -> true | _ -> false);
  let effectful = branch yes (seq (say "effect") (str "yes")) (str "no") in
  check "effectful value joins with temp" (match value effectful with
    [Py.If (_, [Py.Expr _; Py.Assign (a, _) ], [Py.Assign (b, _)])], Py.Name c ->
      a = b && b = c
    | _ -> false);
  check "effectful call without setup still needs temp" (match value
    (branch yes (say "yes") (say "no")) with
    [Py.If (_, [Py.Assign _], [Py.Assign _])], Py.Name _ -> true | _ -> false);
  List.iter (fun k -> check "continuation pushed into branches"
      (match lower k effectful with
       [Py.If (_, body, orelse)] -> body <> [] && (k = C.Discard || orelse <> []) | _ -> false))
    [C.Return; C.Assign "out"; C.Declare "out"; C.Discard];
  check "sequence preserves result" (lower C.Return (seq (say "first") conditional) =
    Py.Expr (Py.Runtime ("print_endline", [Py.Str "first"])) :: lower C.Return conditional);
  check "nested condition" (match value (branch effectful conditional (str "no")) with
    [Py.If _], Py.IfExp {test = Py.Name _; _} -> true | _ -> false);
  (* Probe the argument list directly: frontend optimization can remove these
     cases before the backend sees them. *)
  let assert_spill first =
    check "earlier argument evaluated before later setup"
      (match C.lower_args (ctx ()) [first; effectful; str "last"] with
       Py.Assign (saved, _) :: Py.If _ :: [], [Py.Name read; Py.Name _; Py.Str "last"] ->
         saved = read
       | _ -> false)
  in
  assert_spill (Lam.mutvar x);
  assert_spill (say "first call");
  assert_spill conditional;
  check "literals do not need spilling" (match C.lower_args (ctx ())
    [str "first"; effectful] with [Py.If _], Py.Str "first" :: _ -> true | _ -> false);
  List.iter (fun kind -> check "top-level Single retains effects"
      (C.lower_group (ctx ()) (Lam_group.Single (kind, x, say "top")) =
       [Py.Assign (name, Py.Runtime ("print_endline", [Py.Str "top"]))]))
    [Lam_group.Strict; Lam_group.StrictOpt; Lam_group.Alias; Lam_group.Variable];
  check "top-level Nop retains branch effects"
    (match C.lower_group (ctx ()) (Lam_group.Nop effectful) with
     [Py.If (_, [Py.Expr _], [])] -> true | _ -> false);
  check "shadowing has separate names"
    (name <> C.py_ident (Ident.create_local "x"));
  print_endline "Lam continuation lowering tests passed"


let run_python program assertions expected =
  let path = Filename.temp_file "melpy_lowering_" ".py" in
  let output = Filename.temp_file "melpy_lowering_" ".stdout" in
  Fun.protect
    ~finally:(fun () -> Sys.remove path; Sys.remove output)
    (fun () ->
      let oc = open_out path in
      output_string oc (Py_dump.render program ^ assertions);
      close_out oc;
      check "generated Python executes"
        (Sys.command ("python3 " ^ Filename.quote path ^ " > " ^ Filename.quote output) = 0);
      let ic = open_in output in
      let actual = really_input_string ic (in_channel_length ic) in
      close_in ic;
      check "argument side effects execute once and in order" (actual = expected))

let () =
  let x = Ident.create_local "mutable" in
  let mutation = branch yes
      (seq (Lam.assign x (str "new")) (str "second")) (str "wrong") in
  let stmts, args = C.lower_args (ctx ()) [Lam.mutvar x; mutation; Lam.mutvar x] in
  run_python
    ([Py.Assign (C.py_ident condition, Py.Bool true);
      Py.Assign (C.py_ident x, Py.Str "old")] @ stmts @
     [Py.Assign ("result", Py.Tuple args)])
    "assert result == ('old', 'second', 'new')\n" "";
  let later = branch yes (seq (say "second") (str "value")) (str "wrong") in
  let stmts, args = C.lower_args (ctx ())
      [say "first"; later; say "third"] in
  run_python
    ([Py.Assign (C.py_ident condition, Py.Bool true)] @ stmts @
     [Py.Assign ("result", Py.Tuple args)])
    "assert result == (None, 'value', None)\n" "first\nsecond\nthird\n";
  print_endline "Generated Python argument evaluation tests passed"

let () =
  let user = Ident.create_local "_mel_tmp" in
  let context = ctx () in
  (* Force the old allocator's next result to equal this live user binding,
     independent of how many identifiers previous tests have allocated. *)
  context.next_temp <- Melstd.Ident.stamp user;
  let groups =
    [ Lam_group.Single (Lam_group.Strict, user,
        seq (say "init") (str "original"));
      Lam_group.Nop (log [branch yes
        (seq (say "effect") (str "joined")) (str "wrong")]);
      Lam_group.Nop (log [Lam.var user]) ]
  in
  let program = List.concat_map (C.lower_group context) groups in
  run_python (Py.Assign (C.py_ident condition, Py.Bool true) :: program)
    "" "init\neffect\njoined\noriginal\n";
  print_endline "Generated temporary namespace collision regression passed"

let int n = Lam.const (Lam.Constant.Const_int { i = Int32.of_int n; comment = None })
let prim primitive args =
  (* Keep constants from folding in Lam.prim before lowering is exercised. *)
  let args = List.map (fun arg ->
    Lam.prim ~primitive:Lam_primitive.Popaque ~args:[arg] ~loc:Location.none) args in
  Lam.prim ~primitive ~args ~loc:Location.none
let () =
  let emit primitive args assertions =
    let stmts, expr = value (prim primitive args) in
    run_python (stmts @ [Py.Assign ("result", expr)]) assertions ""
  in
  List.iter (fun (cmp, expected) ->
    emit (Lam_primitive.Pintcomp cmp) [int (-1); int 2]
      ("assert type(result) is bool and result is " ^ expected ^ "\n"))
    Lam_compat.Integer_comparison.[Ceq, "False"; Cne, "True";
      Clt, "True"; Cgt, "False"; Cle, "True"; Cge, "False"];
  let id = Ident.create_local "probe" in
  let stmts, expr = value (prim Lam_primitive.Pisint [Lam.var id]) in
  run_python [Py.Function {name = "probe"; params = [C.py_ident id];
                          body = stmts @ [Py.Return expr]}]
    "for x in [0, -2147483648, 2147483647]:\n    assert probe(x) is True\nfor x in [True, False, 's', {}, (), None, 1.5]:\n    assert probe(x) is False\n" "";
  List.iter (fun (offset, range, index, expected) ->
    emit (Lam_primitive.Pisout offset) [int range; int index]
      ("assert type(result) is bool and result is " ^ expected ^ "\n"))
    [0, 3, -1, "True"; 0, 3, 3, "False"; 0, 3, 4, "True";
     0, -1, -1, "True"; 0, -1, 0, "True"; 0, -2, -1, "True";
     -1, 2147483647, -2147483648, "False";
     -1, 2147483646, -2147483648, "True";
     1, 0, -1, "False"; 1, 2147483647, 2147483647, "True"];
  let saved = !Js_config.check_div_by_zero in
  Fun.protect ~finally:(fun () -> Js_config.check_div_by_zero := saved) (fun () ->
    List.iter (fun checked ->
      Js_config.check_div_by_zero := checked;
      List.iter (fun (primitive, fn, expected) ->
        let stmts, expr = value (prim primitive [int (-7); int 2]) in
        check "configured division helper"
          (stmts = [] && expr = Py.Runtime
            ("caml_int32." ^ fn ^ (if checked then "" else "unchecked"),
             [Py.Int (-7); Py.Int 2]));
        run_python [Py.Assign ("result", expr)]
          ("assert type(result) is int and result == " ^ expected ^ "\n") "")
        [Lam_primitive.Pdivint, (if checked then "div" else "div_"), "-3";
         Lam_primitive.Pmodint, "mod_", "-1"];
      List.iter (fun primitive ->
        let zero = prim primitive [int 1; int 0] in
        check "unused division is effectful" (match lower C.Discard zero with
          | [Py.Expr (Py.Runtime _)] -> true | _ -> false);
        check "division branch cannot be IfExp" (match value
          (branch yes zero (int 1)) with
          | [Py.If _], Py.Name _ -> true | _ -> false))
        [Lam_primitive.Pdivint; Lam_primitive.Pmodint]) [true; false]);
  run_python []
    "from melange_runtime import caml_int32 as i\nimport math\nfor fn in [i.div, i.mod_]:\n    try:\n        fn(1, 0)\n    except i.CamlError:\n        pass\n    else:\n        raise AssertionError('missing zero check')\nassert i.div_unchecked(1, 0) == 0\nassert math.isnan(i.mod_unchecked(1, 0))\nassert i.div_unchecked(-2147483648, -1) == -2147483648\nassert i.mod_unchecked(-2147483648, -1) == 0\n" "";
  (* Comparison arguments execute once, left to right, including later setup. *)
  let a = seq (say "left") (int 1) in
  let b = branch yes (seq (say "right") (int 2)) (int 0) in
  List.iter (fun primitive ->
    let stmts, expr = value (prim primitive [a; b]) in
    run_python (Py.Assign (C.py_ident condition, Py.Bool true) ::
      stmts @ [Py.Assign ("result", expr)])
      "assert result is True\n" "left\nright\n")
    [Lam_primitive.Pintcomp Lam_compat.Integer_comparison.Clt;
     Lam_primitive.Pisout 0];
  print_endline "Integer lowering and generated Python regressions passed"

let () =
  let stmts, expr = value (prim (Lam_primitive.Poffsetint 1) [int 2147483647]) in
  run_python (stmts @ [Py.Assign ("result", expr)])
    "assert result == -2147483648\n" "";
  let rendered = Py_dump.render
    [Py.Function {name = "nested"; params = [];
                  body = [Py.Return (Py.Runtime ("caml_int32.add", [Py.Int 1; Py.Int 2]))]}] in
  check "nested runtime call imports its module"
    (String.starts_with ~prefix:("# Generated by Melange (Python target). Do not edit.\n" ^
      "from melange_runtime import caml_int32\n\n") rendered)

let () =
  let i = Ident.create_local "loop" in
  let x = Ident.create_local "counter" in
  let unit = Lam.unit in
  let for_ a b dir body = Lam.for_ i a b dir body in
  let execute e assertions expected =
    let stmts, expr = value e in
    run_python (Py_pass_scope.apply (stmts @ [Py.Assign ("result", expr)]))
      assertions expected
  in
  List.iter (fun (a, b, dir, expected) ->
    execute (for_ (int a) (int b) dir
      (branch (prim (Lam_primitive.Pintcomp Lam_compat.Integer_comparison.Ceq)
        [Lam.var i; int a]) (say "first") (say "last")))
      "assert result is None\n" expected)
    [2147483646, 2147483647, Asttypes.Upto, "first\nlast\n";
     -2147483647, -2147483648, Asttypes.Downto, "first\nlast\n";
     2, 1, Asttypes.Upto, ""; 1, 2, Asttypes.Downto, "";
     2, 2, Asttypes.Upto, "first\n"; 2, 2, Asttypes.Downto, "first\n"];
  (* The first bound is a mutable read; the second has setup that changes it. *)
  execute (Lam.mutlet x (int 1)
    (for_ (Lam.mutvar x)
       (seq (say "stop") (seq (Lam.assign x (int 9)) (int 2)))
       Asttypes.Upto (say "body")))
    "assert result is None\n" "stop\nbody\nbody\n";
  List.iter (fun (a, b, dir, expected) ->
    execute (for_ (seq (say "start") (int a))
      (seq (say "stop") (int b)) dir (say "body"))
      "assert result is None\n" expected)
    [1, 2, Asttypes.Upto, "start\nstop\nbody\nbody\n";
     2, 1, Asttypes.Upto, "start\nstop\n";
     2, 1, Asttypes.Downto, "start\nstop\nbody\nbody\n";
     1, 2, Asttypes.Downto, "start\nstop\n"];
  let incr = Lam.assign x (prim Lam_primitive.Paddint [Lam.mutvar x; int 1]) in
  let cond = prim (Lam_primitive.Pintcomp Lam_compat.Integer_comparison.Clt)
      [Lam.mutvar x; int 3] in
  let loop = Lam.while_ (seq (say "condition") (seq incr cond)) (say "body") in
  execute (Lam.mutlet x (int 0) loop) "assert result is None\n"
    "condition\nbody\ncondition\nbody\ncondition\n";
  execute (Lam.mutlet x (int 0) (Lam.while_ cond incr))
    ("assert result is None\nassert " ^ C.py_ident x ^ " == 3\n") "";
  (* Each unit-valued operation must reach every continuation, including a
     function return, and remain usable in lower_expr. *)
  List.iter (fun operation ->
    List.iter (fun k ->
      let stmts = lower k operation in
      let program, assertion = match k with
        | C.Return ->
            [Py.Function {name = "probe"; params = []; body = stmts}],
            "assert probe() is None\n"
        | C.Assign _ | C.Declare _ -> stmts, "assert out is None\n"
        | C.Discard -> stmts, ""
      in
      run_python (Py_pass_scope.apply program) assertion "")
      [C.Return; C.Assign "out"; C.Declare "out"; C.Discard];
    execute operation "assert result is None\n" "")
    [for_ (int 1) (int 0) Asttypes.Upto unit;
     Lam.while_ (Lam.const Lam.Constant.Const_js_false) unit;
     Lam.mutlet x (int 0) (Lam.assign x (int 1))];
  check "unused mutable binding retained"
    (lower C.Discard (Lam.mutlet x (say "init") unit) =
     [Py.Assign (C.py_ident x, Py.Runtime ("print_endline", [Py.Str "init"]))]);
  let range = Ident.create_local "range" in
  let context = C.create_context ~exports:[range] () in
  let program = List.concat_map (C.lower_group context)
      [Lam_group.Single (Lam_group.Strict, range, str "user range");
       Lam_group.Nop (for_ (int 1) (int 1) Asttypes.Upto (say "body"));
       Lam_group.Nop (log [Lam.var range])] in
  run_python (Py_pass_scope.apply program) "" "body\nuser range\n";
  print_endline "Loop and mutable-variable lowering regressions passed"

(* NAT-770: construct grouped Lam directly, including forms optimized away by
   the source frontend. Every scope/capture assertion executes printed Python. *)
let fn params body = Lam.function_ ~arity:(List.length params) ~params ~body
    ~attr:Lambda.default_function_attribute
let call ?(status=Lam.App_infer_full) f args = Lam.apply f args
    { ap_loc = Location.none; ap_inlined = Lambda.Default_inline; ap_status = status }
let execute lam assertions =
  let program = C.lower (ctx ()) (C.Declare "result") lam in
  run_python (Py_pass_scope.apply program) assertions ""
let fails thunk = try ignore (thunk ()); false with Location.Error _ -> true

let () =
  let x = Ident.create_local "class" and y = Ident.create_local "len" in
  execute (call (fn [] (int 42)) []) "assert result == 42\n";
  execute (call (fn [x] (Lam.var x)) [int 9]) "assert result == 9\n";
  execute (call (fn [x;y] (prim Paddint [Lam.var x; Lam.var y])) [int 1;int 2])
    "assert result == 3\n";
  check "unknown application uses Curry"
    (value (call ~status:Lam.App_na (Lam.var x) [int 1]) =
     ([], Py.Runtime ("curry._1", [Py.Name (C.py_ident x); Py.Int 1])));
  execute (call (fn [x;y] (int 0)) [int 1])
    "assert result._arity == 1\nassert result(2) == 0\n";
  check "recursive data fails closed" (fails (fun () ->
    value (Lam.letrec [x, int 0] (Lam.var x))));
  let f = Ident.create_local "fact" in
  let fact = fn [x] (branch (prim (Pintcomp Lam_compat.Integer_comparison.Cle) [Lam.var x; int 1])
      (int 1) (prim Pmulint [Lam.var x;
        call (Lam.var f) [prim Psubint [Lam.var x;int 1]]])) in
  execute (Lam.letrec [f,fact] (call (Lam.var f) [int 6])) "assert result == 720\n";
  let g = Ident.create_local "odd" in
  let recur other base = fn [x] (branch (prim (Pintcomp Ceq) [Lam.var x;int 0])
      (int base) (call (Lam.var other) [prim Psubint [Lam.var x;int 1]])) in
  execute (Lam.letrec [f,recur g 1;g,recur f 0] (call (Lam.var f) [int 6]))
    "assert result == 1\n";
  let outer = Ident.create_local "outer" in
  let inner = fn [] (seq (Lam.assign outer (prim Paddint [Lam.mutvar outer;int 1]))
      (Lam.mutvar outer)) in
  let middle = fn [] (call inner []) in
  let expr = call (fn [] (Lam.mutlet outer (int 0)
      (seq (call middle []) (Lam.mutvar outer)))) [] in
  let program = lower (C.Declare "result") expr in
  check "nonlocal declaration" (let text = Py_dump.render program in
    List.mem ("nonlocal " ^ C.py_ident outer)
      (List.map String.trim (String.split_on_char '\n' text)));
  run_python (Py_pass_scope.apply program) "assert result == 1\n" "";
  let global = lower (C.Declare "result")
      (Lam.mutlet outer (int 0) (seq (call middle []) (Lam.mutvar outer))) in
  check "global declaration" (List.mem ("global " ^ C.py_ident outer)
      (List.map String.trim (String.split_on_char '\n' (Py_dump.render global))));
  run_python (Py_pass_scope.apply global) "assert result == 1\n" "";
  execute (call (call (fn [x] (fn [y]
      (prim Paddint [Lam.var x;Lam.var y]))) [int 3]) [int 4])
    "assert result == 7\n";
  (* An inner binding with the same spelling has a different compiler stamp. *)
  let shadow = Ident.create_local "outer" in
  execute (call (fn [] (Lam.mutlet outer (int 3)
      (seq (call (fn [] (Lam.mutlet shadow (int 8)
        (Lam.assign shadow (int 9)))) []) (Lam.mutvar outer)))) [])
    "assert result == 3\n";
  print_endline "Function, recursion, direct call and lexical mutation tests passed"

let () =
  let i = Ident.create_local "i" and j = Ident.create_local "j" in
  let local = Ident.create_local "local" in
  let capture body assertions =
    let program = lower C.Discard body in
    run_python (Py_pass_scope.apply
      ([Py.Assign ("captures", Py.List []);
        Py.Assign ("print_endline", Py.Attr (Py.Name "captures", "append"))] @ program))
      assertions "" in
  capture (Lam.for_ i (int 0) (int 4) Asttypes.Upto
    (Lam.let_ Lam_compat.Strict local (Lam.var i)
      (log [fn [] (Lam.var local)])))
    "assert [f() for f in captures] == list(range(5))\n";
  capture (Lam.for_ i (int 0) (int 1) Asttypes.Upto
    (Lam.for_ j (int 0) (int 1) Asttypes.Upto
      (log [fn [] (prim Paddint [prim Pmulint [Lam.var i;int 10];Lam.var j])])) )
    "assert [f() for f in captures] == [0, 1, 10, 11]\n";
  capture (Lam.mutlet i (int 0)
    (Lam.while_ (prim (Pintcomp Clt) [Lam.mutvar i;int 5])
      (Lam.mutlet local (Lam.mutvar i)
        (seq (log [fn [] (seq (Lam.assign local
          (prim Paddint [Lam.mutvar local;int 1])) (Lam.mutvar local))])
          (Lam.assign i (prim Paddint [Lam.mutvar i;int 1]))))))
    "assert [f() for f in captures] == [1, 2, 3, 4, 5]\nassert [f() for f in captures] == [2, 3, 4, 5, 6]\n";
  print_endline "For, nested loop and mutable while closure tests passed"

let () =
  let x = Ident.create_local "unit" in
  execute (call (fn [x] (Lam.var x)) [Lam.const (Lam.Constant.Const_js_undefined {is_unit=true})])
    "assert result is None\n";
  let expression = call (seq (say "callee") (fn [x] (Lam.var x)))
      [seq (say "argument") (int 7)] in
  run_python (Py_pass_scope.apply (lower (C.Declare "result") expression))
    "assert result == 7\n" "callee\nargument\n";
  let x = Ident.create_local "loop_local" and i = Ident.create_local "i" in
  let body = Lam.for_ i (int 0) (int 1) Asttypes.Upto
      (Lam.mutlet x (Lam.var i)
        (seq (log [fn [] (Lam.assign x (prim Paddint [Lam.mutvar x;int 10]))])
          (log [fn [] (Lam.mutvar x)]))) in
  let program = lower C.Discard body in
  run_python (Py_pass_scope.apply
    ([Py.Assign ("captures", Py.List []);
      Py.Assign ("print_endline", Py.Attr (Py.Name "captures", "append"))] @ program))
    "captures[0]()\nassert captures[1]() == 10\nassert captures[3]() == 1\ncaptures[2]()\nassert captures[3]() == 11\n" "";
  print_endline "Unit parameters, call order and shared loop cells passed"

(* Exercise Curry dispatch on surviving Lam, independently of normalization. *)
let () =
  let x = Ident.create_local "x" and y = Ident.create_local "y" in
  let f = fn [x;y] (prim Paddint [Lam.var x;Lam.var y]) in
  execute (call ~status:Lam.App_na f [int 2;int 3]) "assert result == 5\n";
  List.iter (fun status ->
    execute (call ~status f [int 2])
      "assert result._arity == 1\nassert result(3) == 5\n";
    execute (call ~status (fn [x] (fn [y] (prim Paddint [Lam.var x;Lam.var y])))
      [int 2;int 3]) "assert result == 5\n")
    [Lam.App_na;Lam.App_infer_full];
  for n = 1 to 9 do
    let args = List.init n (fun _ -> int 1) in
    let _, expr = value (call ~status:Lam.App_na (Lam.var x) args) in
    check "arity selects Curry entry point"
      (match expr with
       | Py.Runtime (name, _) -> name = (if n <= 8 then "curry._" ^ string_of_int n else "curry.app")
       | _ -> false)
  done;
  execute (prim Pfull_apply [f;int 2;int 3]) "assert result == 5\n";
  print_endline "Curry partial, over-application and full-apply lowering passed"

let () =
  let left = Ident.create_local "left" and right = Ident.create_local "right" in
  let check_pair setup expected =
    List.iter (fun (cmp, expected) ->
      let program = lower (C.Declare "result")
          (prim (Pintcomp cmp) [Lam.var left;Lam.var right]) in
      run_python (setup @ Py_pass_scope.apply program)
        ("assert result is " ^ (if expected then "True\n" else "False\n")) "")
      [Lam_compat.Integer_comparison.Ceq,expected;Cne,not expected] in
  let l = C.py_ident left and r = C.py_ident right in
  let ref_cell = Py.Runtime ("caml_ref.make", [Py.Int 0]) in
  check_pair [Py.Assign (l,ref_cell);Py.Assign (r,ref_cell)] false;
  check_pair [Py.Assign (l,ref_cell);Py.Assign (r,Py.Name l)] true;
  check_pair [Py.Assign (l,Py.Runtime ("caml_int32.add", [Py.Int 1000;Py.Int 1]));
    Py.Assign (r,Py.Int 1001)] true;
  check_pair [Py.Assign (l,Py.Bool true);Py.Assign (r,Py.Int 1)] false;
  let closure = Py.Lambda {params=[];body=Py.Int 0} in
  check_pair [Py.Assign (l,closure);Py.Assign (r,closure)] false;
  check_pair [Py.Assign (l,closure);Py.Assign (r,Py.Name l)] true;
  print_endline "Physical equality and inequality lowering passed"

let () =
  let tag name = Lam.const (Lam.Constant.Const_pointer name) in
  check "constant polyvariant retains distinct runtime category"
    (value (tag "Tag") = ([], Py.Runtime ("caml_polyvar.poly_tag", [Py.Str "Tag"])));
  execute (prim (Pintcomp Ceq) [tag "TagaByhPYOm";tag "TageaMIUBgY"])
    "assert result is True\n";
  execute (prim (Pintcomp Cne) [tag "TagaByhPYOm";tag "TageaMIUBgY"])
    "assert result is False\n";
  execute (prim (Pintcomp Ceq) [tag "Tag";str "Tag"])
    "assert result is False\n";
  print_endline "Constant polyvariant physical equality lowering passed"

(* Blocks are probed directly because optimization can erase their primitives. *)
let () =
  let make info args = prim (Pmakeblock (7, info, Asttypes.Mutable)) args in
  execute (make Lam.Tag_info.Blk_tuple [int 1]) "assert result == (1,)\n";
  execute (make (Blk_record [|"class";"0";"from"|]) [int 1;int 2;int 3])
    "assert list(result) == ['class', '0', 'from']\nassert result.ocaml_tag == 7\nassert result.ocaml_fields == ('class', '0', 'from')\nassert result.ocaml_kind == 'fields'\n";
  let constant = Lam.Constant.Const_block (4, Blk_record [|"from"|],
      [Lam.Constant.Const_block (0, Blk_tuple, [Lam.Constant.Const_int {i=3l;comment=None}])]) in
  execute (Lam.const constant)
    "assert result['from'] == (3,)\nassert result.ocaml_tag == 4\n";
  let r = Ident.create_local "r" in
  let record = make (Blk_record [|"z";"a"|]) [int 10;int 20] in
  let with_record body = Lam.let_ Lam_compat.Strict r record body in
  List.iter (fun info ->
    execute (with_record (prim (Pfield (1, info)) [Lam.var r]))
      "assert result == 20\n")
    [Lam_compat.Field_dbg_info.Fld_record {name="a";mutable_flag=Asttypes.Mutable};
     Fld_na ""];
  execute (prim (Pfield (1,Fld_tuple)) [make Blk_tuple [int 10;int 20]])
    "assert result == 20\n";
  List.iter (fun info ->
    execute (with_record (seq (prim (Psetfield (1,info)) [Lam.var r;int 30])
      (Lam.var r))) "assert result['a'] == 30\n";
    execute (with_record (prim (Psetfield (1,info)) [Lam.var r;int 30]))
      "assert result is None\n";
    let mutation = prim (Psetfield (1,info))
      [seq (say "object") (Lam.var r);seq (say "value") (int 30)] in
    run_python (Py_pass_scope.apply (lower C.Discard (with_record mutation)))
      "" "object\nvalue\n")
    [Lam_compat.Set_field_dbg_info.Fld_record_set "a";Fld_set_na];
  execute (with_record (prim (Pduprecord Record_regular) [Lam.var r]))
    "assert result.ocaml_tag == 7\nassert result.ocaml_fields == ('z', 'a')\nassert result == {'z': 10, 'a': 20}\n";
  let ref_ = make (Blk_record [|"contents"|]) [int 2147483647] in
  List.iter (fun (offset,expected) ->
    execute (Lam.let_ Lam_compat.Strict r ref_
      (seq (prim (Poffsetref offset) [Lam.var r]) (Lam.var r)))
      ("assert result['contents'] == " ^ expected ^ "\n");
    execute (Lam.let_ Lam_compat.Strict r ref_
      (prim (Poffsetref offset) [Lam.var r])) "assert result is None\n")
    [1,"-2147483648";-2,"2147483645"];
  List.iter (fun tag ->
    let rejects f = try ignore (f ()); false with Location.Error _ -> true in
    check "unsupported block fails closed"
      (rejects (fun () -> value (make tag [])));
    check "unsupported constant block fails closed"
      (rejects (fun () -> value (Lam.const (Lam.Constant.Const_block (0,tag,[]))))))
    [Blk_module_export;Blk_na "";
     Blk_class];
  let caml_block = Ident.create_local "caml_block"
  and caml_ref = Ident.create_local "caml_ref" in
  let context = C.create_context ~exports:[caml_block;caml_ref] () in
  let program = C.lower context (C.Declare (C.binding_name context caml_block))
      record @ C.lower context (C.Declare (C.binding_name context caml_ref)) ref_ in
  run_python (Py_pass_scope.apply program)
    "assert caml_block_['a'] == 20\nassert caml_ref_['contents'] == 2147483647\n" "";
  print_endline "Tuple, record, descriptor, copy, offset and rejection lowering passed"

let () =
  let r = Ident.create_local "boundary" in
  let cell = prim (Pmakeblock (0,Blk_record [|"contents"|],Asttypes.Mutable))
      [int (-2147483648)] in
  execute (Lam.let_ Lam_compat.Strict r cell
    (seq (prim (Poffsetref (-1)) [Lam.var r]) (Lam.var r)))
    "assert result['contents'] == 2147483647\n";
  print_endline "Reference decrement boundary wraparound passed"

(* NAT-774: surviving grouped Lam, including exhaustive and degenerate switches. *)
let () =
  let ctor = Lam.Tag_info.Blk_constructor {name="C";num_nonconst=1;attributes=[]} in
  let inline fields = Lam.Tag_info.Blk_record_inlined
      {name="R";num_nonconst=2;fields;attributes=[]} in
  let make tag info args = prim (Pmakeblock (tag,info,Asttypes.Mutable)) args in
  execute (make 3 ctor [int 7;str "x"])
    "assert result == {'TAG': 3, '_0': 7, '_1': 'x'}\nassert result.ocaml_tag == 3\nassert result.ocaml_fields == ('_0', '_1')\n";
  execute (prim (Pfield (0,Fld_variant)) [make 0 ctor [int 9]]) "assert result == 9\n";
  let r = Ident.create_local "inline" in
  let with_r body = Lam.let_ Lam_compat.Strict r
      (make 1 (inline [|"from";"value"|]) [int 3;int 4]) body in
  execute (with_r (prim (Pfield (0,Fld_record_inline {name="from"})) [Lam.var r]))
    "assert result == 3\n";
  let set = prim (Psetfield (1,Fld_record_inline_set "value")) [Lam.var r;int 8] in
  execute (with_r (seq set (Lam.var r)))
    "assert result == {'TAG': 1, 'from': 3, 'value': 8}\nassert result.ocaml_fields == ('from', 'value')\n";
  execute (with_r set) "assert result is None\n";
  check "reserved TAG field rejected" (fails (fun () -> value (make 0 (inline [|"TAG"|]) [int 1])));
  List.iter (fun attr ->
    let attributes = [Ast_helper.Attr.mk (Location.mknoloc attr) (Parsetree.PStr [])] in
    List.iter (fun info -> check "FFI constructor modifier rejected" (fails (fun () -> value (make 0 info []))))
      [Blk_constructor {name="C";num_nonconst=1;attributes};
       Blk_record_inlined {name="R";num_nonconst=1;fields=[||];attributes}])
    ["mel.as";"mel.tag"];
  let c n = Lam.Constant.Const_int {i=Int32.of_int n;comment=None} in
  List.iter (fun (info,fields) ->
    let constant = Lam.const (Lam.Constant.Const_block (2,info,[c 4])) in
    execute (call (fn [] constant) [])
      ("assert result.ocaml_fields == " ^ fields ^ "\n");
    let f = Ident.create_local "fresh" in
    let x = Ident.create_local "x" in
    execute (Lam.let_ Lam_compat.Strict f (fn [] constant)
      (Lam.let_ Lam_compat.Strict x (call (Lam.var f) [])
        (prim (Pintcomp Cne) [Lam.var x;call (Lam.var f) []])))
      "assert result is True\n")
    [ctor,"('_0',)";inline [|"value"|],"('value',)"];
  let poly = make 0 Blk_poly_var [str "P";int 9] in
  execute poly "from melange_runtime.caml_polyvar import _PolyBlock, _PolyTag\nassert type(result) is _PolyBlock\nassert type(result['NAME']) is _PolyTag\nassert result['VAL'] == 9\nassert result.ocaml_kind == 'poly_variant'\n";
  execute (prim (Pfield (0,Fld_poly_var_tag)) [poly])
    "assert result == 'P'\nassert result.ocaml_hash == 80\n";
  execute (prim (Pfield (1,Fld_poly_var_content)) [poly]) "assert result == 9\n";
  let switch scrut consts blocks fallback = Lam.switch scrut
    {sw_consts_full=fallback=None;sw_consts=consts;sw_blocks_full=fallback=None;
     sw_blocks=blocks;sw_failaction=fallback;sw_names=None} in
  let scrut = Ident.create_local "scrut" in
  let probe consts blocks fallback assertions =
    let body = lower C.Return (switch (Lam.var scrut) consts blocks fallback) in
    run_python [Py.Function {name="probe";params=[C.py_ident scrut];body}]
      assertions "" in
  probe [0,str "zero";1,str "one";2,str "one"] [] (Some (str "default"))
    "assert [probe(i) for i in [0,1,2,3,True]] == ['zero','one','one','default','default']\n";
  probe [] [0,str "C";1,str "D"] None
    "from melange_runtime import caml_block\nassert probe(caml_block.variant(0, (), ())) == 'C'\nassert probe(caml_block.variant(1, (), ())) == 'D'\n";
  probe [0,str "A";1,str "B"] [0,str "C";1,str "D"] (Some (str "default"))
    "from melange_runtime import caml_block\nassert [probe(i) for i in [0,1,2,caml_block.variant(0, (), ()),caml_block.variant(1, (), ()),caml_block.variant(2, (), ())]] == ['A','B','default','C','D','default']\n";
  probe [0,str "A";1,str "B"] [] None "assert probe(0) == 'A'\nassert probe(1) == 'B'\n";
  probe [] [] (Some (str "default")) "assert probe(0) == 'default'\n";
  List.iter (fun k ->
    let lam = switch (seq (say "once") (int 0)) [0,str "ok"] [] None in
    let body = lower k lam in
    let program, assertion = match k with
      | C.Return -> [Py.Function {name="probe";params=[];body}], "assert probe() == 'ok'\n"
      | C.Discard -> body,""
      | _ -> body,"assert out == 'ok'\n" in
    run_python program assertion "once\n")
    [C.Return;C.Assign "out";C.Declare "out";C.Discard];
  List.iter (fun fallback ->
    let e = Lam.stringswitch (seq (say "once") (str "a"))
      ["a",str "ok";"b",str "wrong"] fallback in
    let stmts,expr = value e in
    run_python (stmts @ [Py.Assign ("result",expr)]) "assert result == 'ok'\n" "once\n")
    [None;Some (str "fallback")];
  execute (Lam.stringswitch (Lam.const (Lam.Constant.Const_pointer "A"))
    ["A",str "ok"] (Some (str "wrong"))) "assert result == 'ok'\n";
  execute (Lam.stringswitch (str "missing") ["A",str "wrong"] (Some (str "fallback")))
    "assert result == 'fallback'\n";
  print_endline "Constructor, inline record, polyvariant and switch lowering passed"

let () =
  let tag = Lam.Constant.Pt_constructor
      {name={Lambda.name="C";as_modifier=Some (Lambda.Int 7)};const=1;non_const=0} in
  check "constant constructor modifier rejected" (fails (fun () ->
    value (Lam.const (Lam.Constant.Const_int {i=0l;comment=tag}))));
  execute (Lam.const (Lam.Constant.Const_block (0,Blk_poly_var,
    [Lam.Constant.Const_string {s="Payload";unicode=false};
     Lam.Constant.Const_int {i=8l;comment=None}])))
    "assert result['NAME'] == 'Payload'\nassert result['VAL'] == 8\nassert result.ocaml_kind == 'poly_variant'\n"

(* Switch metadata is checked even for match-only input and unused cases. *)
let () =
  let scrut = Ident.create_local "layout_input" in
  let ctor as_modifier = {Lambda.name="A";as_modifier} in
  let names consts blocks = {Lambda.consts;blocks} in
  let reject metadata =
    check "match-only switch layout rejected" (fails (fun () ->
      value (Lam.switch (Lam.var scrut)
        {sw_consts_full=true;sw_consts=[0,int 3];sw_blocks_full=true;
         sw_blocks=[];sw_failaction=None;sw_names=Some metadata}))) in
  List.iter (fun modifier ->
    reject (names [|ctor (Some modifier)|] [||]);
    reject (names [||]
      [|{Lambda.cstr_name=ctor (Some modifier);tag_name=None}|]))
    Lambda.[Int 10;String "foo";Bool true;Null;Undefined];
  reject (names [||] [|{Lambda.cstr_name=ctor None;tag_name=Some "kind"}|]);
  (* An explicit TAG attribute is still an unsupported custom FFI modifier. *)
  reject (names [||] [|{Lambda.cstr_name=ctor None;tag_name=Some "TAG"}|]);
  print_endline "Match-only constructor layout metadata rejection passed"

let () =
  let make info args = prim (Pmakeblock (0, info, Asttypes.Mutable)) args in
  let extension = make (Blk_extension {exn=true}) [str "Unit.E/1"; int 7] in
  let execute lam assertions =
    run_python (Py_pass_scope.apply (lower (C.Assign "result") lam)) assertions "" in
  execute extension
    "assert result.ocaml_fields == ('MEL_EXN_ID', '_1')\nassert result['_1'] == 7\n";
  execute (make (Blk_extension {exn=false}) [str "Unit.V/1"; int 8])
    "assert result['_1'] == 8\n";
  execute (make (Blk_record_ext {fields=[|"reason"|];exn=true})
    [str "Unit.Record/1"; str "detail"])
    "assert result.ocaml_fields == ('MEL_EXN_ID', 'reason')\n";
  let rejects f = try ignore (f ()); false with Location.Error _ -> true in
  check "extension record ID collision rejected"
    (rejects (fun () -> value (make
      (Blk_record_ext {fields=[|"MEL_EXN_ID"|];exn=true}) [str "E"; str "bad"])));
  check "constant extension ID collision rejected"
    (rejects (fun () -> C.const (Lam.Constant.Const_block
      (0, Blk_record_ext {fields=[|"MEL_EXN_ID"|];exn=false}, []))));
  execute (prim (Pcreate_extension "Lowering.Fresh") [])
    "assert result == 'Lowering.Fresh/1'\n";
  let id = Ident.create_local "caught" in
  let raised = prim Praise [extension] in
  List.iter (fun k ->
    check "try propagates continuations"
      (match lower k (Lam.try_ raised id (Lam.var id)) with
      | [Py.Try {handlers=[{type_=Some (Py.Name "Exception"); _}]; _}] -> true
      | _ -> false)) [C.Return; C.Assign "result"; C.Declare "result"; C.Discard];
  execute (Lam.try_ raised id (prim Pwrap_exn [Lam.var id]))
    "assert result['_1'] == 7\n";
  let e = Ident.create_local "original" in
  execute (Lam.let_ Lam_compat.Strict e extension
    (Lam.try_ (Lam.try_ (prim Praise [Lam.var e]) id
      (prim Praise [Lam.var id])) id
      (prim (Pintcomp Ceq) [Lam.var e; Lam.var id]))) "assert result is True\n";
  execute (prim (Pfield (1,Fld_extension)) [extension]) "assert result == 7\n";
  let record = make (Blk_record_ext {fields=[|"code"|];exn=true})
    [str "R"; int 1] in
  List.iter (fun info ->
    execute (prim (Pfield (1,info)) [record]) "assert result == 1\n")
    [Fld_record_extension {name="code"}; Fld_na ""];
  execute (Lam.let_ Lam_compat.Strict e record
    (seq (prim (Psetfield (1,Fld_record_extension_set "code")) [Lam.var e; int 9])
      (prim (Pfield (1,Fld_na "")) [Lam.var e]))) "assert result == 9\n";
  (* Calls under try must retain the frame and its handler, even if self-tail. *)
  let protected = [Py.Try {body=[Py.Return (Py.Call (Py.Name "f", []))];
    handlers=[{Py.type_=Some (Py.Name "Exception");name=None;body=[Py.Return Py.Unit]}];
    orelse=None;finalbody=None}] in
  check "TCO retains protected call" (Py_pass_tco.maybe_loop Fun.id "f" [] protected = protected);
  print_endline "Exception values, handlers, normalization, identity and TCO passed"

let () =
  let make id = prim (Pmakeblock (0, Blk_extension {exn=true}, Asttypes.Immutable))
    [str id] in
  List.iter (fun id ->
    run_python (Py_pass_scope.apply (lower (C.Assign "result") (make id)))
      ("assert result is caml_exceptions.nullary(" ^ Printf.sprintf "%S" id ^ ")\n") "")
    ["Not_found"; "End_of_file"; "Division_by_zero"; "Stack_overflow"; "User.E/1"];
  let c = Lam.Constant.Const_string {s="User.Constant/1";unicode=false} in
  run_python (Py_pass_scope.apply (lower (C.Assign "result")
    (Lam.const (Lam.Constant.Const_block (0, Blk_extension {exn=false}, [c])))))
    "assert result is caml_exceptions.nullary('User.Constant/1')\n" "";
  print_endline "Nullary extension singleton lowering passed"

(* NAT-775: construct exits directly; source optimizations can erase them. *)
let () =
  let catch body id params handler = Lam.staticcatch body (id,params) handler in
  let exit id args = Lam.staticraise id args in
  let a = Ident.create_local "a" and b = Ident.create_local "b" in
  let caught = Ident.create_local "caught" in
  let tuple = prim (Pmakeblock (0,Blk_tuple,Asttypes.Immutable)) [Lam.var a;Lam.var b] in
  let probe lam assertions expected =
    run_python (Py_pass_scope.apply (lower (C.Assign "result") lam)) assertions expected in
  probe (catch (exit 1 [seq (say "left") (int 3);seq (say "right") (int 4)])
    1 [a;b] tuple) "assert result == (3,4)\n" "left\nright\n";
  List.iter (fun fired -> List.iter (fun k ->
    let lam = catch (if fired then exit 1 [] else seq (say "body") (int 5))
        1 [] (seq (say "handler") (int 7)) in
    let body = lower k lam in
    let program,assertions = match k with
      | C.Return -> [Py.Function {name="f";params=[];body}],
          ("assert f() == " ^ (if fired then "7\n" else "5\n"))
      | C.Discard -> body,""
      | _ -> body,("assert result == " ^ (if fired then "7\n" else "5\n")) in
    run_python (Py_pass_scope.apply program) assertions
      (if fired then "handler\n" else "body\n"))
    [C.Return;C.Discard;C.Assign "result";C.Declare "result"]) [true;false];
  probe (catch (catch (exit 1 [int 8]) 2 [] (int 99)) 1 [a] (Lam.var a))
    "assert result == 8\n" "";
  probe (catch (catch (exit 1 []) 1 [] (exit 1 [int 9])) 1 [a] (Lam.var a))
    "assert result == 9\n" "";
  probe (catch (Lam.try_ (exit 1 [int 10]) caught (int 99)) 1 [a] (Lam.var a))
    "assert result == 10\n" "";
  let error = prim Praise [prim (Pmakeblock (0,Blk_extension {exn=true},Asttypes.Immutable))
      [str "Failure";str "argument"]] in
  probe (Lam.try_ (catch (exit 1 [seq (say "first") (int 1);
      seq (say "second") error]) 1 [a;b] (say "WRONG")) caught (int 11))
    "assert result == 11\n" "first\nsecond\n";
  let i = Ident.create_local "i" in
  let wrappers = [
    (fun body -> Lam.while_ (int 1) body);
    (fun body -> Lam.for_ i (int 0) (int 2) Asttypes.Upto body)] in
  List.iter (fun wrap -> List.iter (fun wrap2 ->
    probe (catch (seq (wrap (wrap2 (exit 1 [int 12]))) (say "WRONG"))
      1 [a] (Lam.var a)) "assert result == 12\n" "") wrappers) wrappers;
  List.iter (fun wrap -> probe (wrap (catch (exit 1 []) 1 [] (say "iteration")))
      "assert result is None\n" "iteration\niteration\niteration\n")
    [(fun body -> Lam.for_ i (int 0) (int 2) Asttypes.Upto body)];
  (* Loop helpers must propagate exits while retaining per-iteration cells. *)
  probe (call (fn [] (catch (Lam.for_ i (int 0) (int 2) Asttypes.Upto
      (Lam.let_ Lam_compat.Strict b (fn [] (Lam.var i)) (exit 1 [int 13]))) 1 [a] (Lam.var a))) [])
    "assert result == 13\n" "" ;
  check "unbound exit rejected" (fails (fun () -> value (exit 999 [])));
  check "arity mismatch rejected" (fails (fun () -> value (catch (exit 1 []) 1 [a] (int 0))));
  check "function boundaries clear exit scope" (fails (fun () -> value
    (catch (fn [] (exit 1 [])) 1 [] (int 0))));
  print_endline "Static exit scope, arguments, loops, try and continuations passed"

let () =
  let catch body id params handler = Lam.staticcatch body (id,params) handler in
  let exit = Lam.staticraise in
  let a = Ident.create_local "arg" and count = Ident.create_local "count" in
  let probe lam assertions = execute lam assertions in
  probe (Lam.let_ Lam_compat.Strict a
      (catch (int 4) 1 [] (int 99)) (prim Paddint [Lam.var a;int 1]))
    "assert result == 5\n";
  probe (catch (catch (exit 2 [int 3]) 2 [a] (exit 1 [Lam.var a]))
    1 [a] (Lam.var a)) "assert result == 3\n";
  probe (Lam.mutlet count (int 0)
    (seq (Lam.while_ (prim (Pintcomp Clt) [Lam.mutvar count;int 3])
      (seq (catch (Lam.while_ (int 1) (exit 1 [])) 1 [] (int 0))
        (Lam.assign count (prim Paddint [Lam.mutvar count;int 1])))) (Lam.mutvar count)))
    "assert result == 3\n";
  let f = Ident.create_local "reentrant" and n = Ident.create_local "n" in
  let recurse = call (Lam.var f) [prim Psubint [Lam.var n;int 1]] in
  let body = catch
    (seq (branch (prim (Pintcomp Cgt) [Lam.var n;int 0]) recurse (int 0))
      (exit 1 [Lam.var n])) 1 [a] (Lam.var a) in
  probe (Lam.letrec [f,fn [n] body] (call (Lam.var f) [int 4]))
    "assert result == 4\n";
  (* A false normal condition after defining a closure, and a condition helper
     taking an exit, both preserve the caller's catch and lexical cells. *)
  let local = Ident.create_local "condition_closure" in
  let cond = Lam.let_ Lam_compat.Strict local (fn [] (int 0)) (exit 1 [int 14]) in
  probe (call (fn [] (catch (Lam.while_ cond (int 0)) 1 [a] (Lam.var a))) [])
    "assert result == 14\n";
  let protected = lower C.Return (catch (int 0) 1 []
      (call (Lam.var f) [int 1])) in
  check "TCO can reach catch handler without crossing a loop"
    (match Py_pass_tco.maybe_loop Fun.id (C.py_ident f) [C.py_ident n] protected with
    | [Py.Function _; Py.While _] -> true | _ -> false);
  let loop = [Py.While {test=Py.Bool true;
      body=[Py.Return (Py.Call (Py.Name "self",[]));Py.Break]}] in
  check "TCO never rewrites a return into the wrong loop"
    (match Py_pass_tco.maybe_loop Fun.id "self" [] loop with
     | [Py.Function _; Py.While _] -> true | _ -> false);
  print_endline "Static exit reentrancy, expression joins, condition helpers and TCO passed"

let () =
  let a = Ident.create_local "first" and b = Ident.create_local "second" in
  let caught = Ident.create_local "argument_exception" in
  let error = prim Praise [prim (Pmakeblock (0,Blk_extension {exn=true},Asttypes.Immutable))
      [str "Not_found"]] in
  execute (Lam.staticcatch
      (Lam.try_ (Lam.staticraise 1 [int 1;error]) caught (int 15))
      (1,[a;b]) (int 99)) "assert result == 15\n";
  print_endline "Argument exceptions caught inside a catch never activate its exit"

let () =
  let prim p args = Lam.prim ~primitive:p ~args ~loc:Location.none in
  let execute lam assertions =
    let pre, expr = value lam in
    run_python (pre @ [Py.Assign ("result", expr)]) assertions "" in
  let none = Lam.const Lam.Constant.lam_none in
  execute none "from melange_runtime import caml_option\nassert result is caml_option.NONE\n";
  List.iter (fun primitive ->
    execute (prim primitive [Lam.unit]) "assert result is None\n")
    [Lam_primitive.Psome_not_nest; Pval_from_option_not_nest];
  execute (prim Psome [none])
    "from melange_runtime import caml_option\nassert type(result) is caml_option.SomeBox\nassert result.depth == 0\n";
  execute (prim Pval_from_option [prim Psome [none]])
    "from melange_runtime import caml_option\nassert result is caml_option.NONE\n";
  execute (prim Pis_not_none [Lam.unit]) "assert result is True\n";
  execute (prim Pis_not_none [none]) "assert result is False\n";
  let fails f = try ignore (f ()); false with Location.Error _ -> true in
  List.iter (fun primitive ->
    check "JS null/undefined primitive rejected" (fails (fun () ->
      value (prim primitive [Lam.unit]))))
    [Lam_primitive.Pis_null; Pis_undefined; Pis_null_undefined;
     Pnull_to_opt; Pundefined_to_opt; Pnull_undefined_to_opt];
  check "JS null constant rejected" (fails (fun () ->
    value (Lam.const Lam.Constant.Const_js_null)));
  let cons = Lam.const (Lam.Constant.Const_block (0,
    Blk_constructor {name="::"; num_nonconst=1; attributes=[]},
    [Const_int {i=7l;comment=None}; Const_int {i=0l;comment=None}])) in
  execute cons
    "assert result == {'hd': 7, 'tl': 0}\nassert result.ocaml_tag == 0\nassert result.ocaml_fields == ('hd', 'tl')\nassert 'TAG' not in result\n";
  execute (prim (Pfield (0, Fld_cons)) [cons]) "assert result == 7\n";
  execute (prim (Pfield (1, Fld_cons)) [cons]) "assert result == 0\n";
  execute (prim (Pfield (0, Fld_na "")) [cons]) "assert result == 7\n";
  (* Force an actual Lswitch: the frontend often optimizes list matches to if. *)
  execute (Lam.switch cons
    {sw_consts_full=true; sw_consts=[0,str "empty"]; sw_blocks_full=true;
     sw_blocks=[0,str "cons"]; sw_failaction=None; sw_names=None})
    "assert result == 'cons'\n";
  print_endline "Option layers, JS primitive rejection and tagless cons switch passed"

let () =
  let prim primitive args = Lam.prim ~primitive ~args ~loc:Location.none in
  List.iter (fun (primitive, left, expected) ->
    let pre, expr = value (prim primitive
      [Lam.const left; seq (say "WRONG") (Lam.const Lam.Constant.Const_js_true)]) in
    run_python (pre @ [Py.Assign ("result", expr)]) expected "")
    [Lam_primitive.Psequand, Lam.Constant.Const_js_false, "assert result is False\n";
     Psequor, Lam.Constant.Const_js_true, "assert result is True\n"];
  print_endline "Boolean pattern helpers preserve short circuit effects"

let () =
  let prim p args = Lam.prim ~primitive:p ~args ~loc:Location.none in
  let fl s = Lam.const (Lam.Constant.Const_float s) in
  check "negative zero literal" (C.const (Lam.Constant.Const_float "-0.") = Py.Num "-0.0");
  check "float division uses IEEE helper" (match value
    (prim Lam_primitive.Pdivfloat [fl "1."; fl "-0."]) with
    | [], Py.Runtime ("caml_float.div", _) -> true | _ -> false);
  List.iter (fun cmp -> check "negated IEEE predicate remains negated"
    (match value (prim (Lam_primitive.Pfloatcomp cmp) [yes; yes]) with
     | [], Py.Unary (Py.Not, Py.Compare _) -> true | _ -> false))
    [Lam_compat.Float_comparison.CFnlt; CFnle; CFngt; CFnge];
  List.iter (fun p ->
    let expr = prim p [yes; seq (say "rhs") (Lam.const Lam.Constant.Const_js_true)] in
    check "statement RHS stays inside short circuit branch"
      (match value expr with [Py.If (_, a, b)], Py.Name _ ->
        List.exists (function Py.Expr _ -> true | _ -> false) a <>
        List.exists (function Py.Expr _ -> true | _ -> false) b | _ -> false))
    [Lam_primitive.Psequand; Psequor];
  check "raw UTF8 and surrogate bytes escape" (Py_dump.quote "\195\169\255\237\160\128" =
      "\"\\xe9\\udcff\\udced\\udca0\\udc80\"");
  List.iter (fun name -> check "runtime aliases reserved" (Py_ident.is_reserved name))
    ["caml_float"; "caml_string"; "caml_bytes"; "caml_format"];
  print_endline "Float, byte strings and short circuit lowering passed"

let () =
  (* Unsafe native indexing is undefined out of bounds. The Python target
     deliberately checks it, so exercise generated code here, not a native
     differential golden that could read or corrupt arbitrary OCaml memory. *)
  let prim p args = Lam.prim ~primitive:p ~args ~loc:Location.none in
  List.iter (fun index ->
    let idx = Lam.const (Lam.Constant.Const_int {i = Int32.of_int index; comment = None}) in
    List.iter (fun p ->
      let args = match p with
        | Lam_primitive.Pstringrefu -> [str "az"; idx]
        | Pbytesrefu -> [prim Pbytes_of_string [str "az"]; idx]
        | _ -> [prim Pbytes_of_string [str "az"]; idx;
                Lam.const (Lam.Constant.Const_char '!')] in
      let pre, expr = value (prim p args) in
      run_python [Py.Function {name = "probe"; params = []; body = pre @ [Py.Return expr]}]
        "from melange_runtime.caml_exceptions import CamlError\ntry:\n    probe()\nexcept CamlError as e:\n    assert e.value['MEL_EXN_ID'] == 'Invalid_argument'\n    assert e.value['_1'] == 'index out of bounds'\nelse:\n    raise AssertionError('unchecked primitive accepted invalid index')\n" "")
      [Lam_primitive.Pstringrefu; Pbytesrefu; Pbytessetu]) [-1; 2];
  List.iter (fun (lit, assertion) ->
    run_python [Py.Assign ("result", C.const (Lam.Constant.Const_float lit))]
      ("import math\n" ^ assertion ^ "\n") "")
    ["0x1_0p1024", "assert result == math.inf";
     "-0x1_0p1024", "assert result == -math.inf";
     "1e309", "assert result == math.inf";
     "-0.0", "assert math.copysign(1., result) == -1.";
     "0x1p-1074", "assert result == float.fromhex('0x1p-1074')"];
  print_endline "Unsafe byte bounds and float literal review regressions passed"

let () =
  let int n = Lam.const (Lam.Constant.Const_int {i=Int32.of_int n;comment=None}) in
  let prim p args = Lam.prim ~primitive:p ~args ~loc:Location.none in
  let self = Ident.create_local "tail" and n = Ident.create_local "n" in
  let call arg = call (Lam.var self) [arg] in
  let next = call (prim Psubint [Lam.var n;int 1]) in
  let done_ = prim (Pintcomp Ceq) [Lam.var n;int 0] in
  let run label body =
    let fn = Lam.function_ ~arity:1 ~params:[n] ~body
      ~attr:Lambda.default_function_attribute in
    let context = ctx () in
    let program = C.lower context C.Return
      (Lam.letrec [self,fn] (call (int 10000))) in
    let program = [Py.Function {name="run";params=[];body=program}]
      |> Py_pass_scope.apply |> Py_pass_tco.apply ~recursive:context.recursive_functions in
    run_python program "assert run() == 42\n" "";
    print_endline label
  in
  (* Force calls in BOTH the static-catch body and its handler. A continue in
     either location must never restart the catch's inner one-shot loop. *)
  let caught = Lam.staticcatch
    (Lam.if_ (prim (Pintcomp Ceq)
       [prim Pmodint [Lam.var n;int 2];int 0])
       next (Lam.staticraise 780 []))
    (780,[]) next in
  run "TCO through static catch body and handler" (Lam.if_ done_ (int 42) caught);
  let local = Ident.create_local "local" in
  let work = Lam.mutlet local (Lam.var n)
      (Lam.seq (Lam.assign local (Lam.var n))
        (Lam.let_ Lam_compat.Strict (Ident.create_local "effect") (int 0)
          (Lam.stringswitch (str "next") ["next",next] (Some (int 0))))) in
  let sw = Lam.switch (Lam.var n)
      {sw_consts_full=false;sw_consts=[0,int 42];sw_blocks_full=true;
       sw_blocks=[];sw_failaction=Some work;sw_names=None} in
  run "TCO through switch, string switch, sequence, let and mutlet" sw

let () =
  let int n = Lam.const (Lam.Constant.Const_int {i=Int32.of_int n;comment=None}) in
  let prim p args = Lam.prim ~primitive:p ~args ~loc:Location.none in
  let f = Ident.create_local "member_f" and g = Ident.create_local "member_g" in
  let make self =
    let n = Ident.create_local "n" in
    Lam.function_ ~arity:1 ~params:[n] ~attr:Lambda.default_function_attribute
      ~body:(Lam.if_ (prim (Pintcomp Ceq) [Lam.var n;int 0]) (int 42)
        (call (Lam.var self) [prim Psubint [Lam.var n;int 1]]))
  in
  let context = ctx () in
  let program = C.lower_group context (Lam_group.Recursive [f,make f;g,make g])
      |> Py_pass_scope.apply |> Py_pass_tco.apply ~recursive:context.recursive_functions in
  run_python program
    (Printf.sprintf "assert %s(10000) == %s(10000) == 42\nassert %s._arity == %s._arity == 1\n"
      (C.py_ident f) (C.py_ident g) (C.py_ident f) (C.py_ident g)) "";
  print_endline "Self-recursive members of a Recursive group preserve arity"


let () =
  let id = Ident.create_local "not_recursive" in
  let fn = Lam.function_ ~arity:0 ~params:[]
    ~attr:Lambda.default_function_attribute ~body:(call (Lam.var id) []) in
  let context = ctx () in
  let program = C.lower_group context (Lam_group.Single (Lam_group.Strict,id,fn)) in
  check "Single function has no Recursive eligibility" (context.recursive_functions = []);
  check "Single function calling a same-named outer binding is unchanged"
    (Py_pass_tco.apply ~recursive:context.recursive_functions program = program);
  let context = ctx () in
  let program = C.lower_group context (Lam_group.Recursive [id,fn]) in
  check "Recursive group records explicit eligibility"
    (context.recursive_functions = [C.py_ident id]);
  check "Recursive eligible function is optimized"
    (Py_pass_tco.apply ~recursive:context.recursive_functions program <> program);
  print_endline "Only Recursive bindings are eligible for self TCO"

let () =
  let field name = Lam.prim
      ~primitive:(Lam_primitive.Pfield (0, Fld_module {name}))
      ~args:[Lam.global_module ~dynamic_import:false (Ident.create_persistent "Stdlib")]
      ~loc:Location.none in
  List.iter (fun (source, target) ->
    check ("Stdlib field " ^ source)
      (value (field source) =
       ([Py.ImportFrom {module_ = "melange_runtime.shim";
          names = [("Stdlib", Some "_mel_stdlib")]}],
        Py.Attr (Py.Name "_mel_stdlib", target))))
    ["abs", "abs"; "@", "append"; "Exit", "_exit_id";
     "max_int", "max_int"; "min_int", "min_int"; "ignore", "ignore"];
  check "predefined exception path preserved"
    (value (field "Not_found") =
      ([], Py.Runtime ("caml_exceptions.builtin_id", [Py.Str "Not_found"])));
  check "unsupported Stdlib fails closed"
    (try ignore (value (field "read_line")); false with Location.Error _ -> true);
  let pre, expression = value (field "abs") in
  run_python (Py_pass_scope.apply
    (Py.Assign ("Stdlib", Py.Int 99) :: pre @
     [Py.Assign ("answer", Py.Call (expression, [Py.Int (-5)]))]))
    "assert Stdlib == 99\nassert answer == 5\n" "";
  let alias = Ident.create_local "_mel_stdlib" in
  let names = Py_ident.create ~exports:[alias] in
  check "shim alias cannot be a source export"
    (Py_ident.name names alias <> "_mel_stdlib")


let () =
  let saved = !Js_config.emit_target in
  Fun.protect ~finally:(fun () -> Js_config.emit_target := saved) (fun () ->
    let call name =
      Lam.prim ~primitive:(Lam_primitive.Pccall { prim_name = name })
        ~args:[] ~loc:Location.none in
    Js_config.emit_target := Python;
    List.iter (fun name ->
      check ("Python runtime exception effects: " ^ name)
        (not (Lam_analysis.no_side_effects (call name))))
      ["caml_make_vect"; "caml_array_make"; "caml_array_create_float";
       "caml_array_sub"; "caml_array_append"; "caml_array_concat";
       "caml_array_blit"; "caml_array_fill"; "caml_array_get"; "caml_array_set";
       "caml_array_dup"; "caml_floatarray_create"; "caml_floatarray_make";
       "caml_floatarray_blit"; "caml_int64_format"; "caml_int64_div";
       "caml_int64_mod"; "caml_int64_compare"; "caml_int64_float_of_bits";
       "caml_int64_bits_of_float"; "caml_int64_of_float"; "caml_int64_to_float";
       "caml_int32_compare"; "caml_int32_bswap"; "caml_int32_bits_of_float";
       "caml_int32_float_of_bits"; "caml_int32_of_float"; "caml_int32_to_float"];
    Js_config.emit_target := Javascript;
    List.iter (fun name ->
      check ("JavaScript runtime purity unchanged: " ^ name)
        (Lam_analysis.no_side_effects (call name)))
      ["caml_make_vect"; "caml_array_make"; "caml_array_dup";
       "caml_int64_float_of_bits"])
