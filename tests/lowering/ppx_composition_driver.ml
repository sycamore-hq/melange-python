(* Copyright (C) 2026 Nathan Sculli. SPDX-License-Identifier: MIT *)
open Ppxlib

let () =
  let rule = Extension.V3.declare "review.raw" Extension.Context.expression
    Ast_pattern.(pstr nil) (fun ~ctxt ->
      let loc = Expansion_context.Extension.extension_point_loc ctxt in
      [%expr [%mel.raw "1 if ready else 0"]]) in
  Driver.V2.register_transformation "review-composition-probe"
    ~preprocess_impl:(fun _ ast -> ast)
    ~preprocess_intf:(fun _ ast -> ast)
    ~rules:[Context_free.Rule.extension rule];
  Driver.run_as_ppx_rewriter ()
