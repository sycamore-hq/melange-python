(* SPDX-License-Identifier: MIT *)
(* Parse declarations rather than scanning text: comments and string contents
   cannot introduce primitive dependencies. Uses the pinned OCaml toolchain. *)
module Symbols = Set.Make (String)
let () =
  let filename = Sys.argv.(1) in
  let channel = open_in filename in
  let lexbuf = Lexing.from_channel channel in
  Location.init lexbuf filename;
  let symbols = ref Symbols.empty in
  let iterator = {
    Ast_iterator.default_iterator with
    value_description = (fun self description ->
      (match description.Parsetree.pval_prim with
       | primitive :: _ -> symbols := Symbols.add primitive !symbols
       | [] -> ());
      Ast_iterator.default_iterator.value_description self description)
  } in
  (if Filename.check_suffix filename ".mli" then
     iterator.signature iterator (Parse.interface lexbuf)
   else
     iterator.structure iterator (Parse.implementation lexbuf));
  close_in channel;
  Symbols.iter print_endline !symbols
