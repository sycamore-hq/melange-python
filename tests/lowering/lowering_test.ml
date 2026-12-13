(* Copyright (C) 2026 Nathan Sculli
   SPDX-License-Identifier: MIT *)
open Melangelib
module C = Lam_compile_python
let ctx = C.create_context
let str s = Lam.const (Lam.Constant.Const_pointer s)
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
