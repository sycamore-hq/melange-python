(* SPDX-License-Identifier: MIT *)
open Ppxlib

let mapper = object
  inherit Ast_traverse.map as super
  method! expression expr =
    match expr.pexp_desc with
    | Pexp_extension ({txt = "review.future"; loc}, payload) ->
        {expr with pexp_desc = Pexp_extension ({txt = "mel.future_ext"; loc}, payload)}
    | _ -> super#expression expr
end

let () =
  Driver.register_transformation "after-melppx" ~impl:mapper#structure;
  Driver.run_as_ppx_rewriter ()
