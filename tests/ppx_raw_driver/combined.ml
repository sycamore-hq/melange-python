(* SPDX-License-Identifier: MIT *)
(* A combined driver may supply its own preprocessor for both AST kinds. *)
let () =
  Ppxlib.Driver.register_transformation "identity"
    ~preprocess_impl:Fun.id ~preprocess_intf:Fun.id;
  Ppxlib.Driver.run_as_ppx_rewriter ()
