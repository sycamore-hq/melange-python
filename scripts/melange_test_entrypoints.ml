(* SPDX-License-Identifier: MIT *)
(* Inspect executed initialization, not punctuation or deferred function bodies.
   Run with the same compiler-libs as the pinned ocamldep used by the classifier. *)
open Asttypes
open Parsetree

let rec path = function
  | Longident.Lident name -> name
  | Longident.Ldot (prefix, name) -> path prefix ^ "." ^ name
  | Longident.Lapply _ -> ""

let last name = List.hd (List.rev (String.split_on_char '.' name))

let test_call name =
  List.mem (last name)
    ["from_suites"; "from_pair_suites"; "from_promise_suites";
     "run_test_tt_main"; "run_test_tt"; "runTestTT_main";
     "assert_equal"; "assert_bool"; "assert_failure";
     "print_endline"; "print_string"; "print_int"; "print_float";
     "printf"; "eprintf"]
  || List.mem name ["Js.log"; "Js.log2"; "Js.log3"; "Js.log4";
                     "Js.Console.log"; "Alcotest.run"]

let has_tests structure =
  let found = ref false in
  let iterator = { Ast_iterator.default_iterator with
    expr = (fun self expression ->
      match expression.pexp_desc with
      | Pexp_function _ | Pexp_lazy _ | Pexp_object _ -> ()
      | Pexp_assert _ -> found := true
      | Pexp_apply ({pexp_desc = Pexp_ident name; _}, _)
          when test_call (path name.txt) -> found := true
      | _ -> Ast_iterator.default_iterator.expr self expression);
    module_expr = (fun self expression ->
      match expression.pmod_desc with
      | Pmod_functor _ -> ()
      | _ -> Ast_iterator.default_iterator.module_expr self expression);
    structure_item = (fun self item ->
      match item.pstr_desc with
      | Pstr_class _ | Pstr_class_type _ -> ()
      | _ -> Ast_iterator.default_iterator.structure_item self item)
  } in
  iterator.structure iterator structure;
  !found

let object_runtime_line structure =
  let line = ref 0 in
  let record loc =
    if !line = 0 then line := loc.Location.loc_start.Lexing.pos_lnum
  in
  let iterator = { Ast_iterator.default_iterator with
    expr = (fun self expression ->
      (match expression.pexp_desc with
       | Pexp_object _ -> record expression.pexp_loc
       | _ -> ());
      Ast_iterator.default_iterator.expr self expression);
    structure_item = (fun self item ->
      (match item.pstr_desc with
       | Pstr_class _ -> record item.pstr_loc
       | _ -> ());
      Ast_iterator.default_iterator.structure_item self item)
  } in
  iterator.structure iterator structure;
  !line

let () =
  let objects = Array.length Sys.argv > 1 && Sys.argv.(1) = "--objects" in
  Array.iteri (fun i filename -> if i > (if objects then 1 else 0) then (
    let channel = open_in filename in
    let structure = Fun.protect ~finally:(fun () -> close_in channel) (fun () ->
      let lexbuf = Lexing.from_channel channel in
      Location.init lexbuf filename;
      Parse.implementation lexbuf) in
    if objects then Printf.printf "%s\t%d\n" filename (object_runtime_line structure)
    else Printf.printf "%s\t%b\n" filename (has_tests structure)
  )) Sys.argv
