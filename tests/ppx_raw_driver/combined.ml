(* SPDX-License-Identifier: MIT *)
(* A combined driver may supply its own preprocessor for both AST kinds. *)
open Ppxlib

let generate_python_raw = ref false

let raw ~loc =
  let open Ast_helper in
  Exp.extension ~loc
    ({txt = "py.raw"; loc},
     PStr [Str.eval ~loc (Exp.constant ~loc
       (Pconst_string ("1 if ready else 0", loc, None)))])

let preprocess_impl ast =
  if not !generate_python_raw then ast else
    let loc = match ast with [] -> Location.none | item :: _ -> item.pstr_loc in
    let open Ast_helper in
    Str.value ~loc Nonrecursive
      [Vb.mk ~loc (Pat.constraint_ ~loc
         (Pat.var ~loc {txt = "generated"; loc})
         (Typ.constr ~loc {txt = Lident "int"; loc} [])) (raw ~loc)] :: ast

let preprocess_intf ast =
  if not !generate_python_raw then ast else
    let loc = match ast with [] -> Location.none | item :: _ -> item.psig_loc in
    let open Ast_helper in
    Sig.attribute ~loc
      (Attr.mk ~loc {txt = "meta"; loc} (PStr [Str.eval ~loc (raw ~loc)])) :: ast

let () =
  Driver.add_arg "--generate-python-raw" (Arg.Set generate_python_raw)
    ~doc:" Generate Python raw after reading the incoming PPX context";
  Driver.register_transformation "identity" ~preprocess_impl ~preprocess_intf;
  Driver.run_as_ppx_rewriter ()
