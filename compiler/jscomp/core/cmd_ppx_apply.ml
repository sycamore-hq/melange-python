open Import

let write_ast (type a) (kind : a Ml_binary.kind) fn (ast : a) =
  Io.write_filev fn
    [
      Ml_binary.magic_of_kind kind;
      Marshal.to_string (!Location.input_name : string) [];
      Marshal.to_string (ast : a) [];
    ]

let temp_ppx_file () =
  Filename.temp_file "ppx" (Filename.basename !Location.input_name)

let apply_rewriter fn_in ppx =
  let fn_out = temp_ppx_file () in
  let comm =
    Printf.sprintf "%s %s %s" ppx (Filename.quote fn_in) (Filename.quote fn_out)
  in
  let ok = Ccomp.command comm = 0 in
  if not ok then Cmd_ast_exception.cannot_run comm;
  if not (Sys.file_exists fn_out) then Cmd_ast_exception.cannot_run comm;
  fn_out

let read_ast (type a) (kind : a Ml_binary.kind) fn : a =
  let { Ast_io.ast; _ } =
    Ast_io.read_exn (File fn) ~input_kind:Necessarily_binary
  in
  match (kind, ast) with
  | Ml, Impl ast -> ast
  | Mli, Intf ast -> ast
  | _ -> assert false

(** [ppxs] are a stack,
    [-ppx1 -ppx2  -ppx3]
    are stored as [-ppx3; -ppx2; -ppx1]
    [fold_right] happens to process the first one *)
let rewrite kind ppxs ast =
  let fn_in = temp_ppx_file () in
  write_ast kind fn_in ast;
  let (temp_file :: temp_files) =
    List.fold_right ppxs ~init:[ fn_in ]
      ~f:(fun ppx (fn_in :: fns : string Nonempty_list.t) ->
        apply_rewriter fn_in ppx :: fns)
  in
  let out = read_ast kind temp_file in
  List.iter ~f:Misc.remove_file (temp_file :: temp_files);
  out

let apply_rewriters ?(restore = true) ?target ~tool_name (type a)
    (kind : a Ml_binary.kind) (ast : a) : a =
  let ppxs = !Clflags.all_ppx in
  (* A driver used as a rewriter must restore its caller's context before
     adding a context for its own subprocess. Its default target is not an
     explicit override of the caller's resolved target. *)
  let ast, target =
    if !Js_config.as_ppx then (
      let ast : a = match kind with
        | Ml_binary.Ml -> Ast_mapper.drop_ppx_context_str ~restore:true ast
        | Ml_binary.Mli -> Ast_mapper.drop_ppx_context_sig ~restore:true ast
      in
      let loc = match kind with
        | Ml_binary.Ml -> (match ast with [] -> Location.none | x :: _ -> x.pstr_loc)
        | Ml_binary.Mli -> (match ast with [] -> Location.none | x :: _ -> x.psig_loc)
      in
      let inherited = match Ast_mapper.get_cookie "melange.target" with
        | None -> None
        | Some {pexp_desc = Pexp_constant
            {pconst_desc = Pconst_string (name, _, _); _}; _} ->
            (match name with
            | "js" -> Some Js_config.Javascript
            | "python" -> Some Js_config.Python
            | _ -> Location.raise_errorf ~loc "invalid compiler target context: %s" name)
        | Some _ -> Location.raise_errorf ~loc "invalid compiler target context"
      in
      let name = function Js_config.Javascript -> "js" | Python -> "python" in
      (match target, inherited with
      | Some explicit, Some caller when explicit <> caller ->
          Location.raise_errorf ~loc
            "PPX target mismatch: --target %s conflicts with compiler target %s"
            (name explicit) (name caller)
      | _ -> ());
      ast, Option.value ~default:(Option.value ~default:!Js_config.emit_target target) inherited)
    else ast, !Js_config.emit_target
  in
  let target = match target with
    | Js_config.Javascript -> "js" | Python -> "python" in
  Ast_mapper.set_cookie "melange.target"
    (Ast_helper.Exp.constant (Ast_helper.Const.string target));
  match ppxs with
  | [] -> ast
  | ppxs -> (
      match kind with
      | Ml_binary.Ml ->
          ast
          |> Ast_mapper.add_ppx_context_str ~tool_name
          |> rewrite Ml ppxs
          |> Ast_mapper.drop_ppx_context_str ~restore
      | Ml_binary.Mli ->
          ast
          |> Ast_mapper.add_ppx_context_sig ~tool_name
          |> rewrite Mli ppxs
          |> Ast_mapper.drop_ppx_context_sig ~restore)
