(* SPDX-License-Identifier: MIT *)
(* Inspect executed initialization, not punctuation or deferred function bodies.
   Run with the same compiler-libs as the pinned ocamldep used by the classifier. *)
open Asttypes
open Parsetree

(* Source inventories report physical source lines, even in bundled fixtures
   containing #line directives for their original compilation units. *)
let source_newlines = ref [||]
let source_lexbuf channel filename =
  let source = In_channel.input_all channel in
  let offsets = ref [] in
  String.iteri (fun i c -> if c = '\n' then offsets := i :: !offsets) source;
  source_newlines := Array.of_list (List.rev !offsets);
  let lexbuf = Lexing.from_string source in
  Location.init lexbuf filename;
  lexbuf

let physical_line loc =
  let offset = loc.Location.loc_start.Lexing.pos_cnum in
  let rec search low high =
    if low >= high then low else
    let mid = (low + high) / 2 in
    if (!source_newlines).(mid) < offset then search (mid + 1) high
    else search low mid
  in 1 + search 0 (Array.length !source_newlines)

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
    if !line = 0 then line := physical_line loc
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

(* Resolve source module paths without loading JavaScript CMIs. Local structures
   are opaque; aliases retain their origin. Opens apply only to known exported
   names, so an unrelated open cannot turn an ordinary identifier into an API. *)
let references structure =
  let bindings = ref [] and opens = ref [] and values = ref [] in
  let found = ref [] in
  let clock = ref 0 in
  let tick () = incr clock; !clock in
  let bind_values names =
    let time = tick () in
    values := List.map (fun name -> name, time) names @ !values
  in
  let belt_names = ["Id"; "Array"; "List"; "Option"; "Int"; "Float"; "Range";
    "SortArray"; "Result"; "Map"; "Set"; "MutableMap"; "MutableSet";
    "HashMap"; "HashSet"; "MutableQueue"; "MutableStack"] in
  let resolve name =
    match String.split_on_char '.' name with
    | [] -> name
    | root :: rest ->
      let latest = ref (root, -1) in
      let consider (origin, time) =
        if time > snd !latest then latest := origin, time
      in
      Option.iter consider (List.assoc_opt root !bindings);
      Option.iter (fun time -> consider ("<local>", time)) (List.assoc_opt root !values);
      List.iter (fun (m, time) ->
        if (m = "Belt" && List.mem root belt_names) ||
           (m = "Domain" && List.mem root ["spawn"; "join"; "DLS"; "get_id"; "self"])
        then consider (m ^ "." ^ root, time)) !opens;
      String.concat "." (fst !latest :: rest)
  in
  let record loc name =
    found := (physical_line loc, resolve name) :: !found
  in
  let qualified loc name =
    match name with Longident.Lident _ -> () | _ -> record loc (path name)
  in
  let scoped f =
    let b = !bindings and o = !opens and v = !values in
    Fun.protect ~finally:(fun () -> bindings := b; opens := o; values := v) f
  in
  let bind name origin = match name with None -> () | Some n -> bindings := (n, (origin, tick ())) :: !bindings in
  let bind_patterns patterns =
    let names = ref [] and modules = ref [] in
    let it = { Ast_iterator.default_iterator with pat = (fun self p ->
      (match p.ppat_desc with
       | Ppat_var n | Ppat_alias (_, n) -> names := n.txt :: !names
       | Ppat_unpack n -> modules := n.txt :: !modules
       | _ -> ());
      Ast_iterator.default_iterator.pat self p) } in
    List.iter (it.pat it) patterns;
    bind_values !names;
    List.iter (fun name -> bind name "<local>") !modules
  in
  let origin expression =
    let rec get e = match e.pmod_desc with
      | Pmod_ident n -> resolve (path n.txt)
      | Pmod_constraint (e, _) -> get e
      | _ -> "<local>"
    in get expression
  in
  let add_open expression =
    match expression.pmod_desc with Pmod_ident n -> opens := (resolve (path n.txt), tick ()) :: !opens | _ -> ()
  in
  let iterator = { Ast_iterator.default_iterator with
    structure = (fun self items -> scoped (fun () -> List.iter (self.structure_item self) items));
    structure_item = (fun self item ->
      match item.pstr_desc with
      | Pstr_module mb ->
        let target = origin mb.pmb_expr in
        self.module_expr self mb.pmb_expr; bind mb.pmb_name.txt target
      | Pstr_recmodule modules ->
        List.iter (fun mb -> bind mb.pmb_name.txt "<local>") modules;
        List.iter (fun mb -> self.module_expr self mb.pmb_expr) modules
      | Pstr_open od -> self.module_expr self od.popen_expr; add_open od.popen_expr
      | Pstr_include incl -> self.module_expr self incl.pincl_mod; add_open incl.pincl_mod
      | Pstr_value (flag, defs) ->
        let patterns = List.map (fun vb -> vb.pvb_pat) defs in
        if flag = Recursive then bind_patterns patterns;
        List.iter (fun vb -> self.value_binding self vb) defs;
        bind_patterns patterns
      | _ -> Ast_iterator.default_iterator.structure_item self item);
    module_expr = (fun self e -> match e.pmod_desc with
      | Pmod_ident n -> record n.loc (path n.txt)
      | Pmod_functor (Named (n, typ), body) -> scoped (fun () ->
          self.module_type self typ; bind n.txt "<local>"; self.module_expr self body)
      | _ -> Ast_iterator.default_iterator.module_expr self e);
    expr = (fun self e -> match e.pexp_desc with
      | Pexp_ident n -> record n.loc (path n.txt)
      | Pexp_construct (n, _) | Pexp_field (_, n) | Pexp_setfield (_, n, _) ->
          qualified n.loc n.txt; Ast_iterator.default_iterator.expr self e
      | Pexp_record (fields, _) ->
          List.iter (fun (n, _) -> qualified n.loc n.txt) fields;
          Ast_iterator.default_iterator.expr self e
      | Pexp_function (params, constraint_, body) -> scoped (fun () ->
          List.iter (fun param -> match param.pparam_desc with
            | Pparam_val (_, default, pattern) ->
              Option.iter (self.expr self) default;
              self.pat self pattern;
              bind_patterns [pattern]
            | Pparam_newtype _ -> ()) params;
          Option.iter (function
            | Pconstraint t -> self.typ self t
            | Pcoerce (a, b) -> Option.iter (self.typ self) a; self.typ self b) constraint_;
          match body with
          | Pfunction_body e -> self.expr self e
          | Pfunction_cases (cases, _, _) -> self.cases self cases)
      | Pexp_open (od, body) -> scoped (fun () ->
          self.module_expr self od.popen_expr; add_open od.popen_expr; self.expr self body)
      | Pexp_letmodule (n, m, body) -> scoped (fun () ->
          let target = origin m in self.module_expr self m; bind n.txt target; self.expr self body)
      | Pexp_let (flag, defs, body) -> scoped (fun () ->
          let patterns = List.map (fun vb -> vb.pvb_pat) defs in
          if flag = Recursive then bind_patterns patterns;
          List.iter (fun vb -> self.value_binding self vb) defs;
          bind_patterns patterns; self.expr self body)
      | _ -> Ast_iterator.default_iterator.expr self e);
    pat = (fun self p ->
      (match p.ppat_desc with
       | Ppat_construct (n, _) | Ppat_type n -> qualified n.loc n.txt
       | Ppat_record (fields, _) -> List.iter (fun (n, _) -> qualified n.loc n.txt) fields
       | _ -> ());
      Ast_iterator.default_iterator.pat self p);
    module_type = (fun self typ ->
      match typ.pmty_desc with
      (* A bare S denotes a module type, never a compilation unit. M.S
         references M in the module namespace. An alias (module M) instead
         denotes a module path, and uses ordinary module binding resolution. *)
      | Pmty_ident n -> qualified n.loc n.txt
      | Pmty_alias n -> record n.loc (path n.txt)
      | Pmty_functor (Named (n, argument), body) -> scoped (fun () ->
          self.module_type self argument; bind n.txt "<local>";
          self.module_type self body)
      | _ -> Ast_iterator.default_iterator.module_type self typ);
    signature = (fun self items -> scoped (fun () -> List.iter (self.signature_item self) items));
    signature_item = (fun self item ->
      match item.psig_desc with
      | Psig_module md ->
          let target = match md.pmd_type.pmty_desc with
            | Pmty_alias n -> resolve (path n.txt) | _ -> "<local>" in
          self.module_type self md.pmd_type; bind md.pmd_name.txt target
      | Psig_recmodule modules ->
          List.iter (fun md -> bind md.pmd_name.txt "<local>") modules;
          List.iter (fun md -> self.module_type self md.pmd_type) modules
      | Psig_modsubst ms ->
          let target = resolve (path ms.pms_manifest.txt) in
          record ms.pms_manifest.loc (path ms.pms_manifest.txt);
          bind (Some ms.pms_name.txt) target
      | Psig_open od ->
          record od.popen_expr.loc (path od.popen_expr.txt);
          opens := (resolve (path od.popen_expr.txt), tick ()) :: !opens
      (* Module-type declarations do not shadow the module namespace.
         Their RHS is walked via module_type above, as are Pwith_modtype RHSs. *)
      | _ -> Ast_iterator.default_iterator.signature_item self item);
    case = (fun self case -> scoped (fun () ->
      self.pat self case.pc_lhs;
      bind_patterns [case.pc_lhs];
      Option.iter (self.expr self) case.pc_guard;
      self.expr self case.pc_rhs));
    typ = (fun self t ->
      (match t.ptyp_desc with
       | Ptyp_constr (n, _) -> record n.loc (path n.txt)
       | Ptyp_package (n, _) -> qualified n.loc n.txt
       | _ -> ());
      Ast_iterator.default_iterator.typ self t)
  } in
  iterator.structure iterator structure;
  List.sort_uniq compare !found

let () =
  if Array.length Sys.argv > 1 && Sys.argv.(1) = "--source-references" then (
    let lexbuf = source_lexbuf stdin "<stdin>" in
    List.iter (fun (line, name) -> Printf.printf "<stdin>\t%d\t%s\n" line name)
      (references (Parse.implementation lexbuf))
  ) else (
    let objects = Array.length Sys.argv > 1 && Sys.argv.(1) = "--objects" in
    let refs = Array.length Sys.argv > 1 && Sys.argv.(1) = "--references" in
    Array.iteri (fun i filename -> if i > (if objects || refs then 1 else 0) then (
      let channel = open_in filename in
      let structure = Fun.protect ~finally:(fun () -> close_in channel) (fun () ->
        let lexbuf = source_lexbuf channel filename in
        Parse.implementation lexbuf) in
      if refs then List.iter (fun (line, name) -> Printf.printf "%s\t%d\t%s\n" filename line name) (references structure)
      else if objects then Printf.printf "%s\t%d\n" filename (object_runtime_line structure)
      else Printf.printf "%s\t%b\n" filename (has_tests structure)
    )) Sys.argv
  )
