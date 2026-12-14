(* Copyright (C) 2026 Nathan Sculli
 *
 * This program is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public
 * License along with this program. If not, see
 * <https://www.gnu.org/licenses/>. *)

(* Lower grouped Lam to Python with explicit result continuations. *)

open Import

let prefer_loc primary fallback =
  if Location.is_none primary then fallback else primary

let rec find_loc lam =
  match lam with
  | Lam.Lvar _ | Lam.Lmutvar _ | Lam.Lglobal_module _ | Lam.Lconst _ ->
      Location.none
  | Lam.Lprim { loc; _ } -> loc
  | Lam.Lapply { ap_info = { ap_loc; _ }; _ } -> ap_loc
  | Lam.Lsend (_, _, _, _, loc) -> loc
  | Lam.Lfunction { body; _ } | Lam.Lifused (_, body) -> find_loc body
  | Lam.Llet (_, _, rhs, body)
  | Lam.Lmutlet (_, rhs, body)
  | Lam.Lsequence (rhs, body)
  | Lam.Lwhile (rhs, body)
  | Lam.Ltrywith (rhs, _, body)
  | Lam.Lstaticcatch (rhs, _, body) ->
      prefer_loc (find_loc rhs) (find_loc body)
  | Lam.Lifthenelse (cond, then_, else_) ->
      prefer_loc (find_loc cond) (prefer_loc (find_loc then_) (find_loc else_))
  | Lam.Lfor (_, start, stop, _, body) ->
      prefer_loc (find_loc start)
        (prefer_loc (find_loc stop) (find_loc body))
  | Lam.Lassign (_, rhs) -> find_loc rhs
  | Lam.Lletrec (bindings, body) ->
      let binding_loc =
        List.fold_left bindings ~init:Location.none ~f:(fun loc (_, rhs) ->
            prefer_loc loc (find_loc rhs))
      in
      prefer_loc binding_loc (find_loc body)
  | Lam.Lswitch (scrut, _) | Lam.Lstringswitch (scrut, _, _) -> find_loc scrut
  | Lam.Lstaticraise (_, args) ->
      List.fold_left args ~init:Location.none ~f:(fun loc arg ->
          prefer_loc loc (find_loc arg))

let construct_name = function
  | Lam.Lvar _ -> "Lvar"
  | Lam.Lmutvar _ -> "Lmutvar"
  | Lam.Lglobal_module _ -> "Lglobal_module"
  | Lam.Lconst _ -> "Lconst"
  | Lam.Lapply _ -> "Lapply"
  | Lam.Lfunction _ -> "Lfunction"
  | Lam.Llet _ -> "Llet"
  | Lam.Lmutlet _ -> "Lmutlet"
  | Lam.Lletrec _ -> "Lletrec"
  | Lam.Lprim _ -> "Lprim"
  | Lam.Lswitch _ -> "Lswitch"
  | Lam.Lstringswitch _ -> "Lstringswitch"
  | Lam.Lstaticraise _ -> "Lstaticraise"
  | Lam.Lstaticcatch _ -> "Lstaticcatch"
  | Lam.Ltrywith _ -> "Ltrywith"
  | Lam.Lifthenelse _ -> "Lifthenelse"
  | Lam.Lsequence _ -> "Lsequence"
  | Lam.Lwhile _ -> "Lwhile"
  | Lam.Lfor _ -> "Lfor"
  | Lam.Lassign _ -> "Lassign"
  | Lam.Lsend _ -> "Lsend"
  | Lam.Lifused _ -> "Lifused"

let first_word text =
  let length = String.length text in
  let rec stop i =
    if i = length || text.[i] = ' ' || text.[i] = '\n' then i else stop (i + 1)
  in
  let n = stop 0 in
  if n = 0 then "primitive" else String.sub text ~pos:0 ~len:n

let primitive_name primitive =
  match primitive with
  | Lam_primitive.Pmakeblock (_, _, Asttypes.Mutable) -> "makemutable"
  | Lam_primitive.Pmakeblock (_, _, Asttypes.Immutable) -> "makeblock"
  | other ->
      let buf = Buffer.create 48 in
      let fmt = Format.formatter_of_buffer buf in
      Lam_print.primitive fmt other;
      Format.pp_print_flush fmt ();
      first_word (Buffer.contents buf)

let unsupported_at loc name =
  Location.raise_errorf ~loc "melange-python: unsupported construct %s" name

let unsupported lam = unsupported_at (find_loc lam) (construct_name lam)

let unsupported_prim ~loc primitive =
  unsupported_at loc (primitive_name primitive)

let predefined_exception name =
  List.mem name ~set:["Not_found"; "Failure"; "Invalid_argument";
    "Division_by_zero"; "End_of_file"; "Match_failure"; "Assert_failure";
    "Stack_overflow"; "Sys_error"; "Out_of_memory"; "Sys_blocked_io"; "Undefined_recursive_module"]

let py_ident = Py_ident.local

(* Only expressions known to have no effects may be discarded or put in an
   IfExp. Keep the default conservative as new IR expressions are added. *)
let rec pure = function
  | Py.Unit | Py.Bool _ | Py.Int _ | Py.Num _ | Py.Str _ | Py.Name _ -> true
  | Py.IfExp { test; body; orelse } -> pure test && pure body && pure orelse
  | _ -> false

let effect_of expr = if pure expr then [] else [ Py.Expr expr ]

type continuation = Return | Assign of string | Declare of string | Discard

type scope = { mutable locals : string list; mutable writes : string list }
type static_exit = { exit_id : int; flag : string; params : string list }

type context = { mutable next_temp : int; mutable python_imports : (string * string) list; names : Py_ident.t;
  mutable recursive_functions : string list; mutable current_self : Ident.t option;
  mutable modules : (string * string) list; mutable module_fields : (string * Py_ident.t) list;
  mutable exits : static_exit list; mutable scopes : scope list; mutable arities : (Ident.t * int) list }
let new_scope () = { locals = []; writes = [] }
let declare ctx name =
  let scope = List.hd ctx.scopes in
  if not (List.mem name ~set:scope.locals) then
    scope.locals <- name :: scope.locals
let remember_arity ctx id = function
  | Lam.Lfunction { arity; _ } -> ctx.arities <- (id, arity) :: ctx.arities
  | _ -> ()
let rec contains_function = function
  | Lam.Lfunction _ -> true
  | lam ->
      let found = ref false in
      ignore (Lam.inner_map lam (fun child ->
        if contains_function child then found := true; child));
      !found

let create_context ?(exports = []) () =
  { next_temp = 0; python_imports = []; modules = []; module_fields = []; names = Py_ident.create ~exports; scopes = [new_scope ()]; arities = []; recursive_functions = []; current_self = None; exits = [] }

let binding_name ctx id = Py_ident.name ctx.names id

(* Unit aliases occupy the reserved namespace when a source export or a Python
   builtin would otherwise be shadowed. Keyword and non-identifier unit paths
   use importlib; package siblings share their canonical qualified identity. *)
let valid_module_identifier name = Py_ident.sanitize name = name

let encoded_unit_alias name =
  let buf = Buffer.create 32 in
  String.iter name ~f:(fun c -> Buffer.add_string buf (Printf.sprintf "%02x" (Char.code c)));
  "_mel_unit_encoded_" ^ Buffer.contents buf

let module_name ctx id =
  let name = Ident.name id in
  if name = "Stdlib" then "_mel_stdlib" else
  match List.assoc_opt name ctx.modules with
  | Some alias -> alias
  | None ->
      let alias = if not (valid_module_identifier name) then encoded_unit_alias name
        else if Py_ident.is_reserved name
          || List.exists ctx.names ~f:(fun (_, bound) -> bound = name)
        then "_mel_unit_" ^ Py_ident.sanitize name else name in
      ctx.modules <- (name, alias) :: ctx.modules;
      alias

(* Reconstruct the export allocator from the dependency's runtime signature,
   including all sibling names: sanitizing a field in isolation loses collisions
   such as x' / x_prime and class / class_. No Python cmj metadata is needed. *)
let module_field ctx id name =
  let unit_name = Ident.name id in
  let names = match List.assoc_opt unit_name ctx.module_fields with
    | Some names -> names
    | None ->
        let md = Env.find_module (Path.Pident id) Env.empty in
        let signature = match md.Types.md_type with
          | Types.Mty_signature signature -> signature
          | _ -> unsupported_at Location.none ("module signature " ^ unit_name) in
        let exports = List.filter_map signature ~f:(function
          | Types.Sig_value (_, {val_kind = Types.Val_prim _; _}, _) -> None
          | Types.Sig_value (id, _, _) | Types.Sig_typext (id, _, _, _)
          | Types.Sig_module (id, _, _, _, _)
          | Types.Sig_class (id, _, _, _) -> Some id
          | _ -> None) in
        let erased = List.filter_map signature ~f:(function
          | Types.Sig_module (id, Types.Mp_absent, _, _, _) -> Some id
          | _ -> None) in
        let names = Py_ident.create ~exports |> List.filter ~f:(fun (id, _) ->
          not (List.exists erased ~f:(Ident.same id))) in
        ctx.module_fields <- (unit_name, names) :: ctx.module_fields;
        names in
  match List.find_opt names ~f:(fun (id, _) -> Ident.name id = name) with
  | Some (_, name) -> name
  | None -> unsupported_at Location.none (unit_name ^ "." ^ name)

let module_imports ctx =
  let needs_importlib name =
    not (valid_module_identifier name) || Py_ident.is_hard_keyword name in
  let imports = List.map (List.sort ~cmp:(fun (a, _) (b, _) -> String.compare a b) ctx.modules)
    ~f:(fun (name, alias) ->
      let sibling = Py.Call (Py.Name "_mel_import_module",
        [Py.Str ("." ^ name); Py.Name "__package__"]) in
      if not (needs_importlib name) then
        let names = [(name, if name = alias then None else Some alias)] in
        Py.If (Py.Name "__package__",
          [Py.Assign (alias, sibling)], [Py.Import names])
      else Py.Assign (alias, Py.IfExp {
        test = Py.Name "__package__";
        body = sibling;
        orelse = Py.Call (Py.Name "_mel_import_module", [Py.Str name])})) in
  (* Always load packaged units by qualified identity: a package initializer
     may already define an attribute with the sibling's name. *)
  if ctx.modules <> [] then Py.ImportFrom {module_ = "importlib";
    names = [("import_module", Some "_mel_import_module")]} :: imports
  else imports

(* Python import syntax NFKC-normalizes identifiers. Non-ASCII paths must
   pass through importlib so the exact validated module string is preserved. *)
let python_module_imports ctx =
  let ascii path = String.for_all path ~f:(fun c -> Char.code c < 128) in
  let needs_importlib = List.exists ctx.python_imports ~f:(fun (path, _) ->
    not (ascii path)) in
  let prefix = if needs_importlib then
    [Py.ImportFrom {module_ = "importlib";
       names = [("import_module", Some "_mel_py_import_module")]}] else [] in
  prefix @ List.map ctx.python_imports ~f:(fun (path, alias) ->
    if ascii path then Py.Import [(path, Some alias)]
    else Py.Assign (alias, Py.Call (Py.Name "_mel_py_import_module", [Py.Str path])))

let export_name_map ?(erased = []) names =
  (* Runtime field lookup must retain the constructor namespace if an erased
     module alias shares its spelling. Aliases have their own Python attributes
     and OCaml normalizes their paths before runtime field access. *)
  let absent, present = List.partition names ~f:(fun (id, _) ->
    List.exists erased ~f:(Ident.same id)) in
  Py.Dict (List.map (absent @ present) ~f:(fun (id, name) -> Py.Str (Ident.name id), Py.Str name))

(* Compiler temporaries are disjoint from source exports and locals. *)
let fresh_temp ctx =
  let name = "_mel_tmp_" ^ string_of_int ctx.next_temp ^ "_" in
  ctx.next_temp <- ctx.next_temp + 1;
  name

let continue k expr =
  match k with
  | Return -> [ Py.Return expr ]
  | Assign name | Declare name -> [ Py.Assign (name, expr) ]
  | Discard -> effect_of expr

let check_attributes = Py_variant_layout.check_attributes

let variant_block ~loc tag fields values =
  if List.length fields <> List.length values then
    unsupported_at loc "constructor field count mismatch";
  if List.mem "TAG" ~set:fields then
    unsupported_at loc "inline constructor field collides with TAG";
  Py.Runtime ("caml_block.variant",
    [Py.Int tag; Py.Tuple (List.map fields ~f:(fun s -> Py.Str s)); Py.Tuple values])

let block ~loc tag info values =
  match info with
  | Lam.Tag_info.Blk_module fields ->
      if List.length fields <> List.length values then
        unsupported_at loc "Blk_module field count mismatch";
      let ids = List.map fields ~f:Ident.create_local in
      let names = Py_ident.create ~exports:ids in
      Py.Runtime ("caml_module.make", [
        export_name_map names;
        Py.Tuple (List.map ids ~f:(fun id -> Py.Str (Py_ident.name names id)));
        Py.Tuple values])
  | Lam.Tag_info.Blk_array -> Py.List values
  | Lam.Tag_info.Blk_tuple -> Py.Tuple values
  | Lam.Tag_info.Blk_record fields ->
      if Array.length fields <> List.length values then
        unsupported_at loc "Blk_record field count mismatch";
      Py.Runtime ("caml_block.make",
        [Py.Int tag; Py.Tuple (List.map (Array.to_list fields) ~f:(fun s -> Py.Str s));
         Py.Tuple values])
  | Lam.Tag_info.Blk_constructor {name; num_nonconst; attributes} ->
      check_attributes ~loc attributes;
      if name = "::" && num_nonconst = 1 then (
        if tag <> 0 || List.length values <> 2 then
          unsupported_at loc "list constructor layout";
        Py.Runtime ("caml_block.make",
          [Py.Int 0; Py.Tuple [Py.Str "hd"; Py.Str "tl"]; Py.Tuple values]))
      else variant_block ~loc tag
        (List.init ~len:(List.length values) ~f:(fun i -> "_" ^ string_of_int i)) values
  | Lam.Tag_info.Blk_record_inlined {fields; attributes; _} ->
      check_attributes ~loc attributes;
      variant_block ~loc tag (Array.to_list fields) values
  | Lam.Tag_info.Blk_extension _ when List.length values = 1 ->
      Py.Runtime ("caml_exceptions.nullary", values)
  | Lam.Tag_info.Blk_extension _ ->
      let fields = List.init ~len:(List.length values) ~f:(fun i ->
        if i = 0 then "MEL_EXN_ID" else "_" ^ string_of_int i) in
      Py.Runtime ("caml_block.make", [Py.Int 0;
        Py.Tuple (List.map fields ~f:(fun s -> Py.Str s)); Py.Tuple values])
  | Lam.Tag_info.Blk_record_ext {fields; _} ->
      if Array.exists fields ~f:(fun name -> name = "MEL_EXN_ID") then
        unsupported_at loc "inline extension field collides with MEL_EXN_ID";
      let fields = "MEL_EXN_ID" :: Array.to_list fields in
      if List.length fields <> List.length values then
        unsupported_at loc "Blk_record_ext field count mismatch";
      Py.Runtime ("caml_block.make", [Py.Int 0;
        Py.Tuple (List.map fields ~f:(fun s -> Py.Str s)); Py.Tuple values])
  | Lam.Tag_info.Blk_poly_var ->
      (match values with
       | [name; value] -> Py.Runtime ("caml_polyvar.poly_block", [name; value])
       | _ -> unsupported_at loc "Blk_poly_var field count mismatch")
  | other ->
      let name, issue = match other with
        | Blk_module_export -> "Blk_module_export", "M3"
        | Blk_class -> "Blk_class", "M3"
        | Blk_na _ -> "Blk_na", "M3"
        | Blk_array | Blk_tuple | Blk_record _ | Blk_constructor _
        | Blk_module _ | Blk_record_inlined _ | Blk_poly_var | Blk_extension _ | Blk_record_ext _ -> assert false in
      unsupported_at loc (name ^ " (reserved for " ^ issue ^ ")")

let rec const = function
  | Lam.Constant.Const_string { s; _ } -> Py.Str s
  | Lam.Constant.Const_pointer name ->
      Py.Runtime ("caml_polyvar.poly_tag", [Py.Str name])
  | Lam.Constant.Const_int { i; comment } ->
      (match Lam.Constant.modifier_of_pointer_info comment with
       | Some _ -> unsupported_at Location.none "mel.as constructor layout modifier"
       | None -> ());
      Py.Int (Int32.to_int i)
  | Lam.Constant.Const_char c -> Py.Int (Char.code c)
  | Lam.Constant.Const_float lit ->
      let f = float_of_string lit in
      if Float.is_finite f then
        let text = Printf.sprintf "%.17g" f in
        Py.Num (if String.contains text '.' || String.contains text 'e'
                then text else text ^ ".0")
      else
        let spelling = if Float.is_nan f then "nan"
          else if f < 0. then "-inf" else "inf" in
        Py.Runtime ("caml_float.of_string", [Py.Str spelling])
  | Lam.Constant.Const_int64 i -> Py.Num (Int64.to_string i)
  | Lam.Constant.Const_js_true -> Py.Bool true
  | Lam.Constant.Const_js_false -> Py.Bool false
  | Lam.Constant.Const_block (tag, info, values) ->
      block ~loc:Location.none tag info (List.map values ~f:const)
  | Lam.Constant.Const_js_undefined { is_unit = true } -> Py.Unit
  | Lam.Constant.Const_js_undefined { is_unit = false } ->
      Py.Runtime ("caml_option.none", [])
  | Lam.Constant.Const_some value ->
      Py.Runtime ("caml_option.some", [const value])
  | Lam.Constant.Const_js_null ->
      unsupported_at Location.none "JavaScript null constant"
  | Lam.Constant.Const_float_array values ->
      Py.List (List.map values ~f:(fun value -> const (Lam.Constant.Const_float value)))
  | Lam.Constant.Const_module_alias -> Py.Unit

(* Statement continuations flow through bindings, sequences and branches.
   Value position is separate: only it needs to join effectful branches in a
   temporary. Ident stamps preserve shadowing without alias substitution. *)
let curry_call fn args =
  let n = List.length args in
  if n >= 1 && n <= 8 then
    Py.Runtime ("curry._" ^ string_of_int n, fn :: args)
  else Py.Runtime ("curry.app", [fn; Py.List args])

(* Each active catch owns a one-shot loop. After a source loop or inner
   catch, propagate pending exits by one Python break, stopping at the owning
   catch. No Python exception is involved, including across OCaml try/with. *)
let propagate exits =
  List.map exits ~f:(fun exit -> Py.If (Py.Name exit.flag, [Py.Break], []))

let rec lower ctx k lam =
  match lam with
  | Lam.Lmutlet (id, rhs, body) ->
      declare ctx (binding_name ctx id);
      let pre = lower ctx (Declare (binding_name ctx id)) rhs in
      pre @ lower ctx k body
  | Lam.Llet (_, id, rhs, body) ->
      declare ctx (binding_name ctx id);
      remember_arity ctx id rhs;
      let binding =
        if Lam_hit.hit_variable id body then Declare (binding_name ctx id) else Discard
      in
      let pre = lower ctx binding rhs in
      pre @ lower ctx k body
  | Lam.Lletrec (bindings, body) ->
      let pre = lower_recursive ctx bindings in
      pre @ lower ctx k body
  | Lam.Lsequence (first, second) ->
      let pre = lower ctx Discard first in
      pre @ lower ctx k second
  | Lam.Lifthenelse (cond, then_, else_) ->
      let pre, test = lower_expr ctx cond in
      let body = lower ctx k then_ in
      let orelse = lower ctx k else_ in
      pre @ [ Py.If (test, body, orelse) ]
  | Lam.Lswitch (scrut, sw) ->
      Py_variant_layout.check_switch_names ~loc:(find_loc scrut) sw.sw_names;
      let pre, expr = lower_expr ctx scrut in
      let temp = fresh_temp ctx in
      let obj = Py.Name temp in
      let is_int = Py.Runtime ("caml_int32.is_int", [obj]) in
      let cases =
        List.map sw.sw_consts ~f:(fun (tag, action) ->
          (Py.Boolean (Py.And, is_int, Py.Compare (Py.Eq, obj, Py.Int tag)), action)) @
        List.map sw.sw_blocks ~f:(fun (tag, action) ->
          (Py.Boolean (Py.And, Py.Unary (Py.Not, is_int),
            Py.Compare (Py.Eq, Py.Attr (obj, "ocaml_tag"), Py.Int tag)), action)) in
      pre @ [Py.Assign (temp, expr)] @ lower_cases ctx k cases sw.sw_failaction
  | Lam.Lstringswitch (scrut, cases, fallback) ->
      let pre, expr = lower_expr ctx scrut in
      let temp = fresh_temp ctx in
      (* _PolyTag is a str subclass; equality must also accept Lam names. *)
      let cases = List.map cases ~f:(fun (name, action) ->
        (Py.Compare (Py.Eq, Py.Name temp, Py.Str name), action)) in
      pre @ [Py.Assign (temp, expr)] @ lower_cases ctx k cases fallback
  | Lam.Lstaticcatch (body, (exit_id, ids), handler) ->
      let outer = ctx.exits in
      let flag = fresh_temp ctx in
      declare ctx flag;
      let params = List.map ids ~f:(binding_name ctx) in
      List.iter params ~f:(declare ctx);
      let exit = { exit_id; flag; params } in
      ctx.exits <- exit :: outer;
      let body = Fun.protect ~finally:(fun () -> ctx.exits <- outer)
          (fun () -> lower ctx k body) in
      let handler = lower ctx k handler in
      (* Bind slots in this frame even when only a loop helper writes them;
         Python nonlocal requires a syntactic binding in the owner. *)
      List.map params ~f:(fun name -> Py.Assign (name, Py.Unit)) @
      [Py.Assign (flag, Py.Bool false);
       Py.While {test = Py.Bool true; body = body @ [Py.Break]}] @
      propagate outer @ [Py.If (Py.Name flag, handler, [])]
  | Lam.Lstaticraise (exit_id, args) ->
      let exit = match List.find_opt ctx.exits ~f:(fun e -> e.exit_id = exit_id) with
        | Some exit -> exit
        | None -> unsupported_at (find_loc lam) "unbound Lstaticraise" in
      if List.length args <> List.length exit.params then
        unsupported_at (find_loc lam) "Lstaticraise arity mismatch";
      (* Snapshot every argument before assigning ANY handler variable or the
         flag. An exception during evaluation must leave the exit inactive. *)
      let snapshots, values = List.split (List.map args ~f:(fun arg ->
        let pre, expr = lower_expr ctx arg in
        let tmp = fresh_temp ctx in
        (pre @ [Py.Assign (tmp, expr)], Py.Name tmp))) in
      let scope = List.hd ctx.scopes in
      scope.writes <- exit.flag :: exit.params @ scope.writes;
      List.concat snapshots @
      List.map2 exit.params values ~f:(fun name value -> Py.Assign (name, value)) @
      [Py.Assign (exit.flag, Py.Bool true); Py.Break]
  | Lam.Ltrywith (body, id, handler) ->
      let caught = fresh_temp ctx in
      let name = binding_name ctx id in
      declare ctx name;
      [Py.Try { body = lower ctx k body;
        handlers = [{Py.type_ = Some (Py.Name "Exception"); name = Some caught;
          body = Py.Assign (name, Py.Runtime
            ("caml_exceptions.internal_to_ocaml_exception", [Py.Name caught]))
            :: lower ctx k handler}]; orelse = None; finalbody = None }]
  | Lam.Lifused (_, body) -> lower ctx k body
  | _ ->
      let stmts, expr = lower_expr ctx lam in
      stmts @ continue k expr

and lower_cases ctx k cases fallback =
  match cases with
  | [] -> (match fallback with None -> [] | Some body -> lower ctx k body)
  | (test, body) :: rest ->
      [Py.If (test, lower ctx k body, lower_cases ctx k rest fallback)]

and lower_expr ctx lam =
  match lam with
  | Lam.Lfunction fn ->
      let name = fresh_temp ctx in
      (lower_function ctx name fn, Py.Name name)
  | Lam.Lletrec (bindings, body) ->
      let pre = lower_recursive ctx bindings in
      let post, expr = lower_expr ctx body in
      (pre @ post, expr)
  | Lam.Lapply { ap_func; ap_args; ap_info } ->
      let arity = match ap_func with
        | Lam.Lfunction { arity; _ } -> Some arity
        | Lam.Lvar id ->
            Option.map (List.find_opt ctx.arities ~f:(fun (key, _) -> Ident.same key id)) ~f:snd
        | Lam.Lprim { primitive = Pfield (_, Fld_module {name});
                       args = [Lam.Lglobal_module {id; dynamic_import = false}]; _ } ->
            if Ident.name id = "Stdlib" && (name = "failwith" || name = "invalid_arg")
            then Some 1 else
            (match Lam_compile_env.query_external_id_info ~dynamic_import:false id name with
             | Some {arity = Single arity; _} -> Lam_arity.get_first_arity arity
             | _ -> None)
        | _ -> None in
      let full = match arity with
        | Some n -> n = List.length ap_args
        | None -> ap_info.ap_status = Lam.App_infer_full in
      (* A Recursive self binding is immutable. Keep its identity visible to
         TCO even when argument lowering introduces setup statements. Other
         callees still need the normal snapshot-before-arguments semantics. *)
      let pre, exprs = match ap_func, ctx.current_self with
        | Lam.Lvar id, Some self when full && Ident.same id self ->
            let pre, args = lower_args ctx ap_args in
            pre, Py.Name (binding_name ctx id) :: args
        | _ -> lower_args ctx (ap_func :: ap_args) in
      (match exprs with
      | fn :: args -> (pre, if full || ap_info.ap_status = Lam.App_uncurry
          then Py.Call (fn, args) else curry_call fn args)
      | [] -> assert false)
  | Lam.Lvar id | Lam.Lmutvar id -> ([], Py.Name (binding_name ctx id))
  | Lam.Lglobal_module {id; dynamic_import = false} ->
      let name = module_name ctx id in
      let pre = if Ident.name id = "Stdlib" then
        [Py.ImportFrom {module_ = "melange_runtime.shim";
          names = [("Stdlib", Some "_mel_stdlib")]}] else [] in
      (pre, Py.Name name)
  | Lam.Lglobal_module _ -> unsupported lam
  | Lam.Lconst constant -> ([], const constant)
  | Lam.Lmutlet (id, rhs, body) ->
      declare ctx (binding_name ctx id);
      let pre = lower ctx (Declare (binding_name ctx id)) rhs in
      let post, expr = lower_expr ctx body in
      (pre @ post, expr)
  | Lam.Llet (_, id, rhs, body) ->
      declare ctx (binding_name ctx id);
      remember_arity ctx id rhs;
      let binding =
        if Lam_hit.hit_variable id body then Declare (binding_name ctx id) else Discard
      in
      let pre = lower ctx binding rhs in
      let post, expr = lower_expr ctx body in
      (pre @ post, expr)
  | Lam.Lsequence (first, second) ->
      let pre = lower ctx Discard first in
      let post, expr = lower_expr ctx second in
      (pre @ post, expr)
  | Lam.Lifthenelse (cond, then_, else_) ->
      let pre, test = lower_expr ctx cond in
      let then_stmts, body = lower_expr ctx then_ in
      let else_stmts, orelse = lower_expr ctx else_ in
      if then_stmts = [] && else_stmts = [] && pure body && pure orelse then
        (pre, Py.IfExp { test; body; orelse })
      else
        let tmp = fresh_temp ctx in
        ( pre @ [ Py.If (test,
                    then_stmts @ continue (Assign tmp) body,
                    else_stmts @ continue (Assign tmp) orelse) ],
          Py.Name tmp )
  | Lam.Lfor (id, start, stop, dir, body) ->
      (* Snapshot both bounds once before entering the loop. The stop setup
         may mutate a name read by start. Endpoint adjustment must not wrap. *)
      let start_stmts, start_expr = lower_expr ctx start in
      let first = fresh_temp ctx in
      let stop_stmts, stop_expr = lower_expr ctx stop in
      let last = fresh_temp ctx in
      let args = match dir with
        | Asttypes.Upto ->
            [Py.Name first; Py.Binary (Py.Add, Py.Name last, Py.Int 1)]
        | Asttypes.Downto ->
            [Py.Name first; Py.Binary (Py.Sub, Py.Name last, Py.Int 1); Py.Int (-1)]
      in
      (* A helper call allocates fresh cells per iteration, while sibling
         closures share mutations to the same loop-local cell. Outer writes
         still resolve through lower_function's lexical declarations. *)
      let body = if contains_function body then
          let helper = fresh_temp ctx in
          (lower_function ~loop_helper:true ctx helper { arity = 1; params = [id]; body;
            attr = Lambda.default_function_attribute } @ [
           Py.Expr (Py.Call (Py.Name helper, [Py.Name (binding_name ctx id)]))] @ propagate ctx.exits)
        else lower ctx Discard body in
      declare ctx (binding_name ctx id);
      (start_stmts @ [Py.Assign (first, start_expr)] @
       stop_stmts @ [Py.Assign (last, stop_expr);
         Py.For { target = binding_name ctx id;
                  iter = Py.Runtime ("range", args); body }] @ propagate ctx.exits, Py.Unit)
  | Lam.Lwhile (cond, body) ->
      let cond_stmts, test = if contains_function cond then
          let helper = fresh_temp ctx in
          (lower_function ~loop_helper:true ctx helper { arity = 0; params = []; body = cond;
            attr = Lambda.default_function_attribute } @
           [Py.Assign (helper ^ "_test", Py.Call (Py.Name helper, []))] @
           propagate ctx.exits, Py.Name (helper ^ "_test"))
        else lower_expr ctx cond in
      let body = if contains_function body then
          let helper = fresh_temp ctx in
          (lower_function ~loop_helper:true ctx helper { arity = 0; params = []; body;
            attr = Lambda.default_function_attribute } @ [
           Py.Expr (Py.Call (Py.Name helper, []))] @ propagate ctx.exits)
        else lower ctx Discard body in
      let loop = if cond_stmts = [] then Py.While { test; body }
        else Py.While { test = Py.Bool true;
          body = cond_stmts @
            [Py.If (Py.Unary (Py.Not, test), [Py.Break], [])] @ body }
      in
      ([loop] @ propagate ctx.exits, Py.Unit)
  | Lam.Lassign (id, rhs) ->
      let name = binding_name ctx id in
      let scope = List.hd ctx.scopes in
      scope.writes <- name :: scope.writes;
      (lower ctx (Assign name) rhs, Py.Unit)
  | Lam.Lifused (_, body) -> lower_expr ctx body
  | Lam.Lprim { primitive; args; loc } -> lower_prim ctx ~loc primitive args
  | Lam.Lswitch _ | Lam.Lstringswitch _ | Lam.Ltrywith _
  | Lam.Lstaticcatch _ | Lam.Lstaticraise _ ->
      let tmp = fresh_temp ctx in
      (lower ctx (Assign tmp) lam, Py.Name tmp)
  | Lam.Lsend _ -> unsupported lam

and lower_function ?self ?(loop_helper = false) ctx name (fn : Lam.lfunction) =
  if fn.arity <> List.length fn.params then
    unsupported_at (find_loc fn.body) "Lfunction arity mismatch";
  let outer = ctx.scopes in
  let previous_self = ctx.current_self in
  ctx.current_self <- self;
  let exits = ctx.exits in
  if not loop_helper then ctx.exits <- [];
  let scope = new_scope () in
  ctx.scopes <- scope :: outer;
  let params = List.map fn.params ~f:(binding_name ctx) in
  List.iter params ~f:(declare ctx);
  let body = Fun.protect ~finally:(fun () -> ctx.scopes <- outer; ctx.exits <- exits; ctx.current_self <- previous_self)
      (fun () -> lower ctx Return fn.body) in
  (* Generated iteration helpers preserve closure cells but are not Lam
     function boundaries. Share caller exit slots, catch their break locally,
     then let the caller propagate after the helper returns. *)
  let body = if loop_helper && exits <> [] then
      [Py.While {test = Py.Bool true; body = body @ [Py.Break]}]
    else body in
  let globals = ref [] and nonlocals = ref [] in
  List.iter (Stdlib.List.sort_uniq String.compare scope.writes) ~f:(fun target ->
    if not (List.mem target ~set:scope.locals) then
      let rec owner = function
        | [] | [_] -> globals := target :: !globals
        | parent :: rest ->
            if List.mem target ~set:parent.locals then
              nonlocals := target :: !nonlocals else owner rest
      in owner outer);
  let declarations =
    (if !globals = [] then [] else [Py.Global !globals]) @
    (if !nonlocals = [] then [] else [Py.Nonlocal !nonlocals]) in
  [Py.Function { name; params; body = declarations @ body };
   Py.Set (Py.TargetAttr (Py.Name name, "_arity"), Py.Int fn.arity)]

and lower_recursive ctx bindings =
  List.iter bindings ~f:(fun (id, rhs) ->
    match rhs with
    | Lam.Lfunction _ -> declare ctx (binding_name ctx id); remember_arity ctx id rhs
    | _ -> unsupported_at (find_loc rhs) "Lletrec non-function binding");
  List.concat_map bindings ~f:(fun (id, rhs) -> match rhs with
    | Lam.Lfunction fn ->
        let name = binding_name ctx id in
        ctx.recursive_functions <- name :: ctx.recursive_functions;
        lower_function ~self:id ctx name fn
    | _ -> assert false)

and lower_args ctx args =
  match args with
  | [] -> ([], [])
  | arg :: rest ->
      let stmts, expr = lower_expr ctx arg in
      let rest_stmts, rest_exprs = lower_args ctx rest in
      (* Later setup must not run before this read or call. Literals alone
         are safe to defer; even a pure Name may read a mutable binding. *)
      let spill =
        match expr with
        | Py.Unit | Py.Bool _ | Py.Int _ | Py.Num _ | Py.Str _ -> false
        | _ -> rest_stmts <> []
      in
      if spill then
        let tmp = fresh_temp ctx in
        (stmts @ [ Py.Assign (tmp, expr) ] @ rest_stmts,
         Py.Name tmp :: rest_exprs)
      else (stmts @ rest_stmts, expr :: rest_exprs)

and lower_prim ctx ~loc primitive args =
  match primitive with
  | Lam_primitive.Pjscomp _ -> Raw_target.reject ~loc "Pjscomp"
  | Lam_primitive.Pvoid_run -> Raw_target.reject ~loc "Pvoid_run"
  | Lam_primitive.Pimport -> Raw_target.reject ~loc "Pimport"
  | Lam_primitive.Pjs_object_create _ -> Raw_target.reject ~loc "Pjs_object_create"
  | Lam_primitive.Pjs_unsafe_downgrade _ -> Raw_target.reject ~loc "Pjs_unsafe_downgrade"
  | Lam_primitive.Pjs_typeof -> Raw_target.reject ~loc "Pjs_typeof"
  | Lam_primitive.Pdebugger -> Raw_target.reject ~loc "Pdebugger"
  | Lam_primitive.Pnull_to_opt -> Raw_target.reject ~loc "Pnull_to_opt"
  | Lam_primitive.Pundefined_to_opt -> Raw_target.reject ~loc "Pundefined_to_opt"
  | Lam_primitive.Pnull_undefined_to_opt -> Raw_target.reject ~loc "Pnull_undefined_to_opt"
  | Lam_primitive.Pis_null -> Raw_target.reject ~loc "Pis_null"
  | Lam_primitive.Pis_undefined -> Raw_target.reject ~loc "Pis_undefined"
  | Lam_primitive.Pis_null_undefined -> Raw_target.reject ~loc "Pis_null_undefined"
  | Lam_primitive.Praw_js_code _ -> Raw_target.reject ~loc "Praw_js_code"
  | Lam_primitive.Pjs_fn_make _ -> Raw_target.reject ~loc "Pjs_fn_make"
  | Lam_primitive.Pjs_fn_method -> Raw_target.reject ~loc "Pjs_fn_method"
  | Lam_primitive.Pjs_apply -> Raw_target.reject ~loc "Pjs_apply"
  | Lam_primitive.Pjs_runtime_apply -> Raw_target.reject ~loc "Pjs_runtime_apply"
  | Lam_primitive.Pjs_function_length -> Raw_target.reject ~loc "Pjs_function_length"
  | Lam_primitive.Pjs_call {ffi = Python (_, spec); arg_types; dynamic_import = false; _} ->
      (* Snapshot operands before resolving the foreign member, including
         erased unit expressions and optional parameters. *)
      let pre, values = List.fold_left args ~init:([], []) ~f:(fun (pre, values) arg ->
        let setup, value = lower_expr ctx arg in
        let tmp = fresh_temp ctx in
        pre @ setup @ [Py.Assign (tmp, value)], values @ [Py.Name tmp]) in
      let operation, result = Py_compile_external_call.lower ~loc
        ~imports:ctx.python_imports spec arg_types values in
      pre @ operation, result
  | Lam_primitive.Pjs_call _ -> Raw_target.reject ~loc "Pjs_call"
  | Lam_primitive.Pinit_mod | Pupdate_mod ->
      unsupported_at loc "recursive modules (module rec init/update)"
  | Lam_primitive.Psequand | Psequor ->
      (match args with
       | [a; b] ->
           let expr = match primitive with
             | Psequand -> Lam.if_ a b (Lam.const Lam.Constant.Const_js_false)
             | _ -> Lam.if_ a (Lam.const Lam.Constant.Const_js_true) b in
           lower_expr ctx expr
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pnot ->
      (match args with
       | [arg] -> let pre, expr = lower_expr ctx arg in
           (pre, Py.Unary (Py.Not, expr))
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pnegfloat | Pfloatofint | Pintoffloat ->
      (match args with
       | [arg] -> let pre, value = lower_expr ctx arg in
           (pre, match primitive with
            | Pnegfloat -> Py.Unary (Py.Neg, value)
            | Pfloatofint -> Py.Runtime ("caml_float.of_int", [value])
            | _ -> Py.Runtime ("caml_float.to_int", [value]))
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Paddfloat | Psubfloat | Pmulfloat | Pdivfloat ->
      let pre, values = lower_args ctx args in
      (match values with
       | [a; b] -> (pre, match primitive with
          | Paddfloat -> Py.Binary (Py.Add, a, b)
          | Psubfloat -> Py.Binary (Py.Sub, a, b)
          | Pmulfloat -> Py.Binary (Py.Mul, a, b)
          | _ -> Py.Runtime ("caml_float.div", values))
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pfloatcomp cmp ->
      let pre, values = lower_args ctx args in
      (match values with
       | [a; b] ->
           let op, negate = match cmp with
             | Lam_compat.Float_comparison.CFeq -> Py.Eq, false
             | CFneq -> Py.NotEq, false
             | CFlt -> Py.Lt, false | CFle -> Py.LtE, false
             | CFgt -> Py.Gt, false | CFge -> Py.GtE, false
             | CFnlt -> Py.Lt, true | CFnle -> Py.LtE, true
             | CFngt -> Py.Gt, true | CFnge -> Py.GtE, true in
           let expr = Py.Compare (op, a, b) in
           (pre, if negate then Py.Unary (Py.Not, expr) else expr)
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pbytes_load_16 _ | Pbytes_load_32 _ | Pbytes_load_64 _
  | Pbytes_set_16 _ | Pbytes_set_32 _ | Pbytes_set_64 _
  | Pstring_load_16 _ | Pstring_load_32 _ | Pstring_load_64 _ | Pbswap16 ->
      let name = match primitive with
        | Pbytes_load_16 _ -> "caml_bytes.load_16"
        | Pbytes_load_32 _ -> "caml_bytes.load_32"
        | Pbytes_load_64 _ -> "caml_bytes.load_64"
        | Pbytes_set_16 _ -> "caml_bytes.set_16"
        | Pbytes_set_32 _ -> "caml_bytes.set_32"
        | Pbytes_set_64 _ -> "caml_bytes.set_64"
        | Pstring_load_16 _ -> "caml_string.load_16"
        | Pstring_load_32 _ -> "caml_string.load_32"
        | Pstring_load_64 _ -> "caml_string.load_64"
        | _ -> "caml_bytes.bswap16" in
      let pre, values = lower_args ctx args in (pre, Py.Runtime (name, values))
  | Lam_primitive.Pstringlength | Pstringrefs | Pstringrefu | Pstringadd
  | Pbyteslength | Pbytesrefs | Pbytesrefu | Pbytessets | Pbytessetu
  | Pbytes_of_string | Pbytes_to_string ->
      let fn = match primitive with
        | Pstringlength -> "caml_string.length"
        | Pstringrefs -> "caml_string.get" | Pstringrefu -> "caml_string.get_unchecked"
        | Pstringadd -> "caml_string.add"
        | Pbyteslength -> "caml_bytes.length"
        | Pbytesrefs -> "caml_bytes.get" | Pbytesrefu -> "caml_bytes.get_unchecked"
        | Pbytessets -> "caml_bytes.set" | Pbytessetu -> "caml_bytes.set_unchecked"
        | Pbytes_of_string -> "caml_bytes.of_string"
        | _ -> "caml_bytes.to_string" in
      let pre, values = lower_args ctx args in
      (pre, Py.Runtime (fn, values))
  | Lam_primitive.Pmakearray ->
      let pre, values = lower_args ctx args in
      (pre, Py.List values)
  | Lam_primitive.Parraylength | Parrayrefs | Parrayrefu | Parraysets | Parraysetu ->
      let fn = match primitive with
        | Parraylength -> "length"
        | Parrayrefs -> "caml_array_get" | Parrayrefu -> "get_unchecked"
        | Parraysets -> "caml_array_set" | _ -> "set_unchecked" in
      let pre, values = lower_args ctx args in
      (pre, Py.Runtime ("caml_array." ^ fn, values))
  | Lam_primitive.Pint64ofint | Pintofint64 | Pnegint64
  | Paddint64 | Psubint64 | Pmulint64 | Pdivint64 | Pmodint64
  | Pandint64 | Porint64 | Pxorint64 | Plslint64 | Plsrint64 | Pasrint64 ->
      let fn = match primitive with
        | Pint64ofint -> "of_int" | Pintofint64 -> "to_int"
        | Pnegint64 -> "neg" | Paddint64 -> "add" | Psubint64 -> "sub"
        | Pmulint64 -> "mul" | Pdivint64 -> "div" | Pmodint64 -> "mod"
        | Pandint64 -> "bit_and" | Porint64 -> "bit_or" | Pxorint64 -> "bit_xor"
        | Plslint64 -> "lsl" | Plsrint64 -> "lsr" | _ -> "asr" in
      let pre, values = lower_args ctx args in
      (pre, Py.Runtime ("caml_int64." ^ fn, values))
  | Lam_primitive.Pint64comp cmp ->
      let pre, values = lower_args ctx args in
      (match values with
       | [a; b] ->
           let op = match cmp with
             | Lam_compat.Integer_comparison.Ceq -> Py.Eq | Cne -> Py.NotEq
             | Clt -> Py.Lt | Cle -> Py.LtE | Cgt -> Py.Gt | Cge -> Py.GtE in
           (pre, Py.Compare (op, a, b))
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pbbswap boxed ->
      let module_ = match boxed with
        | Lam_compat.Boxed_integer.Pint64 -> "caml_int64"
        | Pint32 | Pnativeint -> "caml_int32" in
      let pre, values = lower_args ctx args in
      (pre, Py.Runtime (module_ ^ ".bswap", values))
  | Lam_primitive.Psome | Pval_from_option | Pis_not_none ->
      (match args with
       | [_] ->
           let pre, values = lower_args ctx args in
           let fn = match primitive with
             | Psome -> "some" | Pval_from_option -> "val_from_option"
             | _ -> "is_not_none" in
           (pre, Py.Runtime ("caml_option." ^ fn, values))
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Psome_not_nest | Pval_from_option_not_nest ->
      (match args with
       | [arg] -> lower_expr ctx arg
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pcreate_extension name ->
      (* The public Py library shares the runtime-owned constructor across
         compilation units and repeated imports, rather than declaring a new ID.
         Only lib/py/dune opts into this internal runtime-library build mode;
         ordinary user declarations with the same name remain generative. *)
      if Sys.getenv_opt "MELANGE_INTERNAL_PY_LIBRARY" = Some "1"
         && String.equal name "Py.Exn.Error" then
        ([], Py.Attr (Py.Name "caml_exceptions", "PY_EXN_ERROR_ID"))
      else ([], Py.Runtime ("caml_exceptions.create", [Py.Str name]))
  | Lam_primitive.Pwrap_exn ->
      let pre, values = lower_args ctx args in
      (pre, Py.Runtime ("caml_exceptions.internal_to_ocaml_exception", values))
  | Lam_primitive.Praise ->
      let pre, values = lower_args ctx args in
      (pre @ [Py.Raise {exc = Some (Py.Runtime ("caml_exceptions.CamlError", values));
                         cause = None}], Py.Unit)
  | Lam_primitive.Pfull_apply ->
      (match args with
      | fn :: args ->
          let pre, exprs = lower_args ctx (fn :: args) in
          (match exprs with
          | fn :: args -> (pre, curry_call fn args)
          | [] -> assert false)
      | [] -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pmakeblock (tag, info, _) ->
      let pre, values = lower_args ctx args in
      (pre, block ~loc tag info values)
  | Lam_primitive.Pfield (_, Fld_module {name})
      when predefined_exception name &&
        (match args with [Lam.Lglobal_module m] ->
          Ident.name m.id = "Stdlib" | _ -> false) ->
      ([], Py.Runtime ("caml_exceptions.builtin_id", [Py.Str name]))
  | Lam_primitive.Pfield (_, Fld_module {name})
      when (match args with [Lam.Lglobal_module m] ->
        Ident.name m.id = "Stdlib" | _ -> false) ->
      let member = match name with
        | "@" -> "append"
        | "print_endline" | "print_string" | "print_int" | "print_float"
        | "print_newline" | "print_char" | "string_of_int" | "string_of_float"
        | "string_of_bool" | "int_of_string" | "failwith" | "invalid_arg"
        | "fst" | "snd" | "abs" | "min" | "max" | "max_int" | "min_int" | "ignore" -> name
        | "Exit" -> "_exit_id"
        | _ -> unsupported_at loc ("Stdlib." ^ name ^ " (not in the M2 shim)") in
      ([Py.ImportFrom {module_ = "melange_runtime.shim";
          names = [("Stdlib", Some "_mel_stdlib")]}],
       Py.Attr (Py.Name "_mel_stdlib", member))
  | Lam_primitive.Pfield (_, Fld_module {name}) ->
      (match args with
       | [Lam.Lglobal_module {id; dynamic_import = false}] ->
           let field = module_field ctx id name in
           ([], Py.Attr (Py.Name (module_name ctx id), field))
       | [arg] ->
           let pre, obj = lower_expr ctx arg in
           (pre, Py.Runtime ("caml_module.get", [obj; Py.Str name]))
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pfield (i, info) ->
      (match args with
      | [arg] ->
          let pre, obj = lower_expr ctx arg in
          let expr = match info with
            | Lam_compat.Field_dbg_info.Fld_tuple -> Py.Subscript (obj, Py.Int i)
            | Fld_cons when i = 0 || i = 1 ->
                Py.Subscript (obj, Py.Str (if i = 0 then "hd" else "tl"))
            | Fld_variant -> Py.Subscript (obj, Py.Str ("_" ^ string_of_int i))
            | Fld_poly_var_tag -> Py.Subscript (obj, Py.Str "NAME")
            | Fld_poly_var_content -> Py.Subscript (obj, Py.Str "VAL")
            | Fld_record_extension {name} | Fld_record_inline {name} | Fld_record {name; _} -> Py.Subscript (obj, Py.Str name)
            | Fld_extension -> Py.Subscript (obj, Py.Str (if i = 0 then "MEL_EXN_ID" else "_" ^ string_of_int i))
            | Fld_na _ -> Py.Runtime ("caml_block.field", [obj; Py.Int i])
            | _ -> unsupported_prim ~loc primitive in
          (pre, expr)
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Psetfield (i, info) ->
      let key = match info with
        | Lam_compat.Set_field_dbg_info.Fld_record_set name | Fld_record_inline_set name | Fld_record_extension_set name -> Some name
        | Fld_set_na -> None in
      (match args with
      | [_; _] ->
          let pre, values = lower_args ctx args in
          (match values with
          | [obj; value] ->
              (* A call evaluates the object before the value, unlike Python's
                 subscription assignment, whose RHS executes first. *)
              let key = match key with Some name -> Py.Str name | None -> Py.Int i in
              let fn = match info with
                | Fld_record_set _ | Fld_record_inline_set _ | Fld_record_extension_set _ -> "caml_block.set_named"
                | _ -> "caml_block.set_field" in
              (pre @ [Py.Expr (Py.Runtime (fn, [obj; key; value]))], Py.Unit)
          | _ -> assert false)
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pduprecord Lam_primitive.Record_representation.Record_regular ->
      (match args with
      | [arg] -> let pre, obj = lower_expr ctx arg in
          (pre, Py.Runtime ("caml_block.duplicate", [obj]))
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Poffsetref n ->
      (match args with
      | [arg] -> let pre, arg = lower_expr ctx arg in
          let cell = fresh_temp ctx in
          let target = Py.Subscript (Py.Name cell, Py.Str "contents") in
          (pre @ [Py.Assign (cell, arg);
            Py.Set (Py.TargetSubscript (Py.Name cell, Py.Str "contents"),
              Py.Runtime ("caml_int32.add", [target; Py.Int n]))], Py.Unit)
      | _ -> unsupported_prim ~loc primitive)
  | (Lam_primitive.Paddint | Psubint | Pmulint | Pdivint | Pmodint
    | Pandint | Porint | Pxorint | Plslint | Plsrint | Pasrint) ->
      let fn = match primitive with
        | Paddint -> "add" | Psubint -> "sub" | Pmulint -> "mul"
        | Pdivint -> if !Js_config.check_div_by_zero then "div" else "div_unchecked"
        | Pmodint -> if !Js_config.check_div_by_zero then "mod_" else "mod_unchecked"
        | Pandint -> "land" | Porint -> "lor" | Pxorint -> "lxor"
        | Plslint -> "lsl" | Plsrint -> "lsr" | Pasrint -> "asr"
        | _ -> assert false
      in
      (match args with
      | [_; _] ->
          let stmts, exprs = lower_args ctx args in
          (stmts, Py.Runtime ("caml_int32." ^ fn, exprs))
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pnegint | Poffsetint _ ->
      (match args with
      | [arg] ->
          let stmts, expr = lower_expr ctx arg in
          let fn, exprs = match primitive with
            | Poffsetint n -> "add", [expr; Py.Int n]
            | _ -> "neg", [expr]
          in
          (stmts, Py.Runtime ("caml_int32." ^ fn, exprs))
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pintcomp cmp ->
      (match args with
      | [_; _] ->
          let stmts, exprs = lower_args ctx args in
          (* Ceq/Cne also carry polymorphic physical equality (%eq/%noteq),
             including refs and functions. Python == would compare dict fields
             and coerce bool/int/float categories. *)
          (match cmp, exprs with
          | Lam_compat.Integer_comparison.Ceq, _ ->
              (stmts, Py.Runtime ("caml_phys.equal", exprs))
          | Cne, _ -> (stmts, Py.Runtime ("caml_phys.not_equal", exprs))
          | (Clt | Cgt | Cle | Cge), [a; b] ->
              let op = match cmp with
                | Clt -> Py.Lt | Cgt -> Py.Gt | Cle -> Py.LtE | Cge -> Py.GtE
                | _ -> assert false in
              (stmts, Py.Compare (op, a, b))
          | _ -> assert false)
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Praw_python_code { code; statement } ->
      if statement then ([Py.RawStmt (Py_raw.statements ~loc code)], Py.Unit)
      else ([], Py.RawExpr (Py_raw.expression ~loc code))
  | Lam_primitive.Pis_poly_var_const ->
      (match args with
       | [arg] -> let pre, expr = lower_expr ctx arg in
           (pre, Py.Runtime ("caml_polyvar.is_const", [expr]))
       | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pisint ->
      (match args with
      | [arg] ->
          let stmts, expr = lower_expr ctx arg in
          (stmts, Py.Runtime ("caml_int32.is_int", [expr]))
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pisout offset ->
      (match args with
      | [_; _] ->
          let stmts, exprs = lower_args ctx args in
          (* Compare's left operand executes first. Snapshot both Lam operands
             in their original [range; index] order before reversing them. *)
          (match exprs with
          | [range; index] ->
              let r = fresh_temp ctx in
              let i = fresh_temp ctx in
              let unsigned x = Py.Binary (Py.BitAnd, x, Py.Int 4294967295) in
              (stmts @ [Py.Assign (r, range); Py.Assign (i, index)],
               Py.Compare (Py.Gt,
                 unsigned (Py.Runtime ("caml_int32.add", [Py.Name i; Py.Int offset])),
                 Py.Runtime ("caml_int32.to_int32", [Py.Name r])))
          | _ -> assert false)
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pctconst constant ->
      let pre = List.concat (List.map args ~f:(fun arg ->
        let stmts, expr = lower_expr ctx arg in
        stmts @ [Py.Expr expr])) in
      let value = match constant with
      | Big_endian -> Py.Runtime ("caml_sys.big_endian", [])
      | Ostype -> Py.Runtime ("caml_sys.caml_sys_os_type", [])
      | Ostype_unix -> Py.Compare (Py.Eq,
          Py.Runtime ("caml_sys.caml_sys_os_type", []), Py.Str "Unix")
      | Ostype_win32 -> Py.Compare (Py.Eq,
          Py.Runtime ("caml_sys.caml_sys_os_type", []), Py.Str "Win32")
      | Backend_type -> Py.Runtime ("caml_sys.backend_type", [])
      | Standard_library_default -> Py.Str "" in
      (pre, value)
  | Lam_primitive.Popaque -> (
      match args with
      | [ arg ] -> lower_expr ctx arg
      | _ -> unsupported_prim ~loc primitive)
  | Lam_primitive.Pccall { prim_name = "caml_m2_float_nan" } ->
      ([], Py.Runtime ("caml_float.of_string", [Py.Str "nan"]))
  | Lam_primitive.Pccall { prim_name = "caml_m2_print_endline" } ->
      let stmts, exprs = lower_args ctx args in
      (stmts, Py.Runtime ("print_endline", exprs))
  | Lam_primitive.Pccall { prim_name = "caml_m2_string_of_int" } ->
      let pre, values = lower_args ctx args in
      (pre, Py.Runtime ("caml_format.format_int", Py.Str "%d" :: values))
  | Lam_primitive.Pccall { prim_name = ("caml_int_min" | "caml_int_max" | "caml_float_min" | "caml_float_max" | "caml_string_min" | "caml_string_max") as prim_name } ->
      let pre, values = lower_args ctx args in
      (Py.ImportFrom {module_ = "melange_runtime.shim";
          names = [("Stdlib", Some "_mel_stdlib")]} :: pre,
       Py.Call (Py.Attr (Py.Name "_mel_stdlib",
          if List.mem prim_name ~set:["caml_min"; "caml_int_min"; "caml_float_min"; "caml_string_min"] then "min" else "max"), values))
  | Lam_primitive.Pccall { prim_name } ->
      let pre, values = lower_args ctx args in
      (pre, Py_dispatch_primitive.translate ~loc prim_name values)
  | _ -> unsupported_prim ~loc primitive

let lower_group ctx = function
  | Lam_group.Nop lam -> lower ctx Discard lam
  | Lam_group.Single (_, id, rhs) ->
      declare ctx (binding_name ctx id);
      remember_arity ctx id rhs;
      (match rhs with
      | Lam.Lfunction fn -> lower_function ctx (binding_name ctx id) fn
      | _ -> lower ctx (Declare (binding_name ctx id)) rhs)
  | Lam_group.Recursive bindings -> lower_recursive ctx bindings

let dump_groups groups =
  match Sys.getenv_opt "MELPY_DUMP_LAM" with
  | Some "1" ->
      List.iter groups ~f:(fun group ->
          Format.eprintf "%a@." Lam_group.pp_group group)
  | _ -> ()

(* OCaml erases aliases (Mp_absent) from the runtime module block, even in
   ordinary alias-only units. Python callers still need those public fields.
   Recover only aliases in the final signature, never hidden implementation
   bindings, and include them in the same public-name allocation as values. *)
let render ~typing_env ~signature ~exports ~dependencies ~required_globals groups =
  let rec module_signature env seen mty =
    match Mtype.scrape env mty with
    | Types.Mty_signature sg -> Some sg
    | Types.Mty_alias path when not (List.mem path ~set:seen) ->
        let md = Env.find_module path env in
        module_signature env (path :: seen) md.Types.md_type
    | _ -> None in
  let field env = function
    | Types.Sig_value (_, {val_kind = Types.Val_prim _; _}, _) -> None
    | Types.Sig_value (id, _, _) | Types.Sig_typext (id, _, _, _)
    | Types.Sig_class (id, _, _, _) -> Some (id, None, None)
    | Types.Sig_module (id, presence, md, _, _) ->
        let alias = match presence, md.Types.md_type with
          | Types.Mp_absent, Types.Mty_alias path -> Some path | _ -> None in
        let nested = match alias with
          | Some _ -> None
          | None -> module_signature env [] md.Types.md_type in
        Some (id, alias, nested)
    | _ -> None in
  let typing_env = Env.add_signature signature typing_env in
  let fields = List.filter_map signature ~f:(field typing_env) in
  (* Runtime Lam exports retain signature order, but coercion may rename their
     identifiers. Consume them by position, keeping erased aliases distinct
     from runtime items in other OCaml namespaces with the same spelling. *)
  let remaining = ref exports in
  let fields = List.map fields ~f:(fun (id, alias, nested) ->
    match alias with
    | Some _ -> (id, id, alias, nested)
    | None -> match !remaining with
      | export :: rest -> remaining := rest; (id, export, alias, nested)
      | [] -> unsupported_at Location.none "module signature/export mismatch") in
  let exports = if signature = [] then exports else
    List.map fields ~f:(fun (_, export, _, _) -> export) in
  dump_groups groups;
  let ctx = create_context ~exports () in
  ctx.python_imports <- Py_compile_external_call.imports groups;
  let program = List.concat (List.map groups ~f:(lower_group ctx)) in
  let root_scope = List.map fields ~f:(fun (id, export, _, _) ->
    (id, Py.Call (Py.Name "getattr", [
      Py.Name "_mel_module_self"; Py.Str (binding_name ctx export)]))) in
  let rec path_expr scope = function
    | Path.Pident id when Ident.global id ->
        Py.Runtime ("caml_module.import_unit", [Py.Str (Ident.name id); Py.Name "__package__"])
    | Path.Pident id ->
        (match List.find_opt scope ~f:(fun (bound, _) -> Ident.same bound id) with
        | Some (_, expr) -> expr
        | None -> unsupported_at Location.none ("module alias " ^ Ident.name id))
    | Path.Pdot (parent, name) ->
        Py.Runtime ("caml_module.get", [path_expr scope parent; Py.Str name])
    | Path.Papply _ -> unsupported_at Location.none "functor module alias"
    | Path.Pextra_ty _ -> unsupported_at Location.none "type module alias" in
  let rec required = function
    | Path.Pident id -> List.exists required_globals ~f:(Ident.same id)
    | Path.Pdot (parent, _) -> required parent
    | _ -> false in
  let rec path_key = function
    | Path.Pident id -> Py.Tuple [Py.Str (if Ident.global id then "unit" else "local");
        Py.Str (Ident.name id)]
    | Path.Pdot (parent, name) -> Py.Tuple [Py.Str "field"; path_key parent; Py.Str name]
    | Path.Papply _ | Path.Pextra_ty _ -> unsupported_at Location.none "module alias key" in
  let alias_entry env scope name path =
    let path = Env.normalize_module_path None env path in
    (Py.Str name, Py.Tuple [Py.Lambda {params = []; body = path_expr scope path};
      Py.Bool (required path); path_key path]) in
  (* An alias-free destination can still hide aliases on its source object.
     Complete every concrete public signature; runtime reuses exact matches. *)
  let rec nested_spec env scope sg =
    let env = Env.add_signature sg env in
    let parameter = fresh_temp ctx in
    let fields = List.filter_map sg ~f:(field env) in
    let names = Py_ident.create ~exports:(List.map fields ~f:(fun (id, _, _) -> id)) in
    (* Nested resolvers receive their own module object. Enclosing resolvers
       remain closures, preserving lexical identity rather than name lookup. *)
    let scope = List.map fields ~f:(fun (id, _, _) ->
      (id, Py.Call (Py.Name "getattr", [Py.Name parameter;
        Py.Str (Py_ident.name names id)]))) @ scope in
    Py.Lambda {params = [parameter]; body = Py.Tuple [
      export_name_map ~erased:(List.filter_map fields ~f:(fun (id, alias, _) ->
        Option.map alias ~f:(fun _ -> id))) names;
      Py.List (List.map fields ~f:(fun (id, _, _) -> Py.Str (Py_ident.name names id)));
      Py.Dict (List.filter_map fields ~f:(fun (id, alias, _) ->
        match alias with
        | None -> Some (Py.Str (Py_ident.name names id), Py.Str (Ident.name id))
        | Some _ -> None));
      Py.Dict (List.filter_map fields ~f:(fun (id, alias, _) ->
        Option.map alias ~f:(alias_entry env scope (Py_ident.name names id))));
      Py.Dict (List.filter_map fields ~f:(fun (id, alias, nested) ->
        match alias, nested with
        | None, Some sg ->
            Some (Py.Str (Py_ident.name names id), nested_spec env scope sg)
        | _ -> None))]} in
  let aliases = List.filter_map fields ~f:(fun (_, export, alias, _) ->
    Option.map alias ~f:(alias_entry typing_env root_scope (binding_name ctx export))) in
  let nested = List.filter_map fields ~f:(fun (_, export, alias, nested) ->
    match alias, nested with
    | None, Some sg ->
        Some (Py.Str (binding_name ctx export), nested_spec typing_env root_scope sg)
    | _ -> None) in
  let completion = if aliases = [] && nested = [] then [] else [
    Py.Assign ("_mel_module_self", Py.Runtime ("caml_module.current", [
      Py.Call (Py.Name "globals", [])]));
    Py.Expr (Py.Runtime ("caml_module.complete_unit", [
      Py.Call (Py.Name "globals", []); Py.Dict aliases; Py.Dict nested]))] in
  Lam_module_ident.Hash_set.iter dependencies ~f:(fun dep ->
    if Ident.name dep.id <> "Stdlib" && not (Lam_compile_env.is_pure_module dep)
    then ignore (module_name ctx dep.id));
  List.iter required_globals ~f:(fun id ->
    if Ident.name id <> "Stdlib" then ignore (module_name ctx id));
  let has_initialization = program <> [] || ctx.modules <> [] in
  (* Coercion's final export identifiers follow the public signature, including
     aliases and reordered .mli fields. Allocate only those identifiers: hidden
     or shadowed bindings must neither affect public collisions nor enter the
     runtime lookup map. Preserve signature order in Python's star-import API. *)
  let program = python_module_imports ctx @ module_imports ctx @ program @
    [Py.Assign ("__melange_export_names", export_name_map ~erased:(List.filter_map fields
       ~f:(fun (_, export, alias, _) -> Option.map alias ~f:(fun _ -> export))) ctx.names);
     Py.Assign ("_mel_runtime_fields", Py.Tuple (List.map
       (if signature = [] then exports else List.filter_map fields
          ~f:(fun (_, export, alias, _) -> if alias = None then Some export else None))
       ~f:(fun id -> Py.Str (binding_name ctx id))));
     Py.Assign ("__all__", Py.List (List.map exports ~f:(fun id ->
       Py.Str (binding_name ctx id))))] @ completion in
  (* A try suite retains module scope, unlike a main() function. Snapshot the
     entry-point flag before any OCaml binding runs; imports re-raise unchanged.
     Keep future directives outside the suite (and before generated imports). *)
  let futures, body = List.partition program ~f:(function
    | Py.ImportFrom {module_ = "__future__"; _} -> true | _ -> false) in
  let program = if not has_initialization then program else
    futures @ [
      Py.Assign ("__melange_compiled__",
        Py.Attr (Py.Name "caml_exceptions", "COMPILED_MODULE_MARKER"));
      Py.Assign ("__melange_is_main", Py.Compare (Py.Eq,
        Py.Name "__name__", Py.Str "__main__"));
      Py.Try {body; handlers = [{Py.type_ = Some
          (Py.Attr (Py.Name "caml_exceptions", "CamlError"));
        name = Some "__melange_uncaught";
        body = [Py.If (Py.Name "__melange_is_main",
          [Py.Expr (Py.Runtime ("caml_exceptions.handle_uncaught",
            [Py.Name "__melange_uncaught"]))],
          [Py.Raise {exc = None; cause = None}])]}];
        orelse = None; finalbody = None}] in
  let program = Py_pass_scope.apply program in
  let program = Py_pass_tco.apply ~recursive:ctx.recursive_functions program in
  Py_dump.render program
