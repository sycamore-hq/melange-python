(* SPDX-License-Identifier: MIT *)

type obj
type path
type binary
type parser
type arguments

external str_type : obj = "str" [@@py.module "builtins"]
external dict_type : obj = "dict" [@@py.module "builtins"]
external list_type : obj = "list" [@@py.module "builtins"]
external isinstance : obj -> obj -> bool = "isinstance" [@@py.module "builtins"]
external truthy : obj -> bool = "bool" [@@py.module "builtins"]
external repr : 'a -> string = "repr" [@@py.module "builtins"]
external print : string -> unit = "print" [@@py.module "builtins"]
external as_string : obj -> string = "%identity"
external as_array : obj -> obj array = "%identity"
external get_item : obj -> string -> obj = "getitem" [@@py.module "operator"]
external get : obj -> string -> obj = "get" [@@py.send]
external get_default : obj -> string -> string -> obj = "get" [@@py.send]

external path : string -> path = "Path" [@@py.module "pathlib"]
external pure_path : string -> path = "PurePosixPath" [@@py.module "pathlib"]
external is_absolute : path -> bool = "is_absolute" [@@py.send]
external parts : path -> string array = "parts" [@@py.get]
external path_string : path -> string = "__str__" [@@py.send]
external read_bytes : path -> binary = "read_bytes" [@@py.send]
external decode : binary -> string -> string = "decode" [@@py.send]
external read_text : path -> string = "read_text" [@@py.send]
external encode : string -> string -> binary = "encode" [@@py.send]
external write_bytes : path -> binary -> unit = "write_bytes" [@@py.send]
external contains_byte : binary -> int -> bool = "__contains__" [@@py.send]
external bytes_end_with : binary -> binary -> bool = "endswith" [@@py.send]
external binary_length : binary -> int = "__len__" [@@py.send]

external text_equal : string -> string -> bool = "__eq__" [@@py.send]
external text_less : string -> string -> bool = "__lt__" [@@py.send]
external ends_with : string -> string -> bool = "endswith" [@@py.send]
external split : string -> string -> string array = "split" [@@py.send]
external join : string -> string array -> string = "join" [@@py.send]
external search : string -> string -> obj = "search" [@@py.module "re"]
external load_json : string -> obj = "loads" [@@py.module "json"]
external load_toml : string -> obj = "loads" [@@py.module "tomllib"]

external make_parser : unit -> parser = "ArgumentParser" [@@py.module "argparse"]
external set_description : parser -> string -> unit = "description" [@@py.set]
external add_argument : parser -> string -> unit = "add_argument" [@@py.send]
external add_update_argument : parser -> unit =
  "add_update_argument" [@@py.module "check_melange_baseline"]
external parse_args : parser -> arguments = "parse_args" [@@py.send]
external baseline_arg : arguments -> obj = "baseline" [@@py.get]
external results_arg : arguments -> obj = "results" [@@py.get]
external classification_arg : arguments -> obj = "classification" [@@py.get]
external update_arg : arguments -> bool = "update" [@@py.get]
external parser_exit : parser -> int -> string -> unit = "exit" [@@py.send]
external is_input_error : Py.Exn.t -> bool =
  "is_input_error" [@@py.module "check_melange_baseline"]

module Path_order = struct
  type t = string
  (* JSON strings may contain lone surrogates, which OCaml byte operations
     cannot encode. Preserve Python's code-point ordering at this boundary. *)
  let compare a b = if text_equal a b then 0 else if text_less a b then -1 else 1
end

module Path_map = Map.Make (Path_order)
module Path_set = Set.Make (Path_order)

exception Invalid_input of string

let header = "# SPDX-License-Identifier: MIT"
let invalid message = raise (Invalid_input message)

let valid_path path =
  if text_equal path "" || not (ends_with path ".ml")
     || truthy (search {|[\s\\]|} path) then false
  else
    let parsed = pure_path path in
    not (is_absolute parsed)
    && not (Array.exists (fun part -> text_equal part "..") (parts parsed))
    && text_equal (path_string parsed) path

type entry = { status : string; first_error : string }

let index_entries entries statuses label =
  if not (isinstance entries list_type) then invalid (label ^ " must be a list");
  Array.fold_left (fun indexed entry ->
      let bad_entry () = invalid ("invalid " ^ label ^ " entry: " ^ repr entry) in
      if not (isinstance entry dict_type) then bad_entry ();
      let path = get entry "path" in
      if not (isinstance path str_type) then bad_entry ();
      let path = as_string path in
      if not (valid_path path) then bad_entry ();
      if Path_map.mem path indexed then invalid (join "" [|"duplicate "; label; " path: "; path|]);
      let status = get entry "status" in
      if not (isinstance status str_type && List.exists (text_equal (as_string status)) statuses)
      then invalid (join "" [|"invalid "; label; " status: "; path; ": "; repr status|]);
      let first_error =
        if label = "results" then (
          let value = get_default entry "first_error" "" in
          if not (isinstance value str_type) then invalid (join "" [|"invalid first_error: "; path|]);
          as_string value)
        else ""
      in
      Path_map.add path { status = as_string status; first_error } indexed)
    Path_map.empty (as_array entries)

let compare baseline results classification =
  let files = index_entries (get_item classification "files")
      ["applicable"; "skip"; "support"] "classification" in
  let rows = index_entries (get_item results "results")
      ["pass"; "compile_error"; "execution_error"; "timeout"] "results" in
  let applicable = Path_map.fold (fun path entry paths ->
      if entry.status = "applicable" then Path_set.add path paths else paths)
      files Path_set.empty in
  List.iter (fun path ->
      if not (valid_path path) then invalid ("invalid baseline path: " ^ repr path)) baseline;
  let old_paths = Path_set.of_list baseline in
  if List.length baseline <> Path_set.cardinal old_paths then invalid "duplicate baseline paths";
  if baseline <> Path_set.elements old_paths then invalid "baseline paths must be sorted";
  let stale = Path_set.diff old_paths applicable in
  if not (Path_set.is_empty stale) then
    invalid ("non-applicable baseline paths (review reclassification explicitly): "
             ^ repr (Array.of_list (Path_set.elements stale)));
  let extra = Path_map.fold (fun path _ paths ->
      if Path_set.mem path applicable then paths else Path_set.add path paths)
      rows Path_set.empty in
  if not (Path_set.is_empty extra) then
    invalid ("non-applicable results paths: " ^ repr (Array.of_list (Path_set.elements extra)));
  let regressions = List.filter_map (fun path ->
      match Path_map.find_opt path rows with
      | Some { status = "pass"; _ } -> None
      | Some { status; first_error } ->
          let diagnostic =
            if text_equal first_error "" then "no diagnostic recorded" else first_error in
          Some (path, status, diagnostic)
      | None -> Some (path, "missing", "no diagnostic recorded")) baseline in
  let new_paths = Path_map.fold (fun path entry paths ->
      if entry.status = "pass" && not (Path_set.mem path old_paths)
      then Path_set.add path paths else paths) rows Path_set.empty in
  (old_paths, regressions, new_paths)

let read_baseline baseline_file =
  let raw = read_bytes baseline_file in
  if contains_byte raw 13 || (binary_length raw > 0 && not (bytes_end_with raw (encode "\n" "utf-8")))
  then invalid "baseline must use LF endings and end with a newline";
  let lines = split (decode raw "utf-8") "\n" in
  if lines.(0) <> header then invalid ("baseline line 1 must be exactly " ^ repr header);
  Array.to_list (Array.sub lines 1 (Array.length lines - 2))

let update_baseline baseline_file old_paths new_paths =
  let merged = Path_set.union old_paths new_paths in
  let lines = header :: Path_set.elements merged in
  let lines = Array.of_list (List.rev ("" :: List.rev lines)) in
  write_bytes baseline_file (encode (join "\n" lines) "utf-8");
  print (Printf.sprintf "Updated baseline: %d files; retained all %d existing entries"
           (Path_set.cardinal merged) (Path_set.cardinal old_paths))

let main root =
  let parser = make_parser () in
  set_description parser
    "Fail on lost Melange passes; --update adds passes without removing history.\n\n\
     Reclassified baseline entries are errors in both modes. Review and explicitly\n\
     remove such entries before updating. Updates still exit 1 for regressions and\n\
     retain every existing entry, including failures and missing results.\n";
  List.iter (add_argument parser) ["--baseline"; "--results"; "--classification"];
  add_update_argument parser;
  let args = parse_args parser in
  let resolve arg default =
    path (if isinstance arg str_type then as_string arg else root ^ "/" ^ default)
  in
  let baseline_file = resolve (baseline_arg args) "tests/melange-suite/baseline.txt" in
  let results_file = resolve (results_arg args) "_build/melange-suite/results.json" in
  let classification_file = resolve (classification_arg args) "tests/melange-suite/classification.toml" in
  let checked =
    try
      let baseline = read_baseline baseline_file in
      let results = load_json (read_text results_file) in
      let classification = load_toml (read_text classification_file) in
      let old_paths, regressions, new_paths = compare baseline results classification in
      if update_arg args then update_baseline baseline_file old_paths new_paths;
      Ok (old_paths, regressions, new_paths)
    with
    | Invalid_input message -> Error message
    | Py.Exn.Error error when is_input_error error -> Error (Py.Exn.message error)
  in
  match checked with
  | Error message ->
      parser_exit parser 2 (join "" [|"Melange baseline: "; message; "\n"|]);
      2
  | Ok (old_paths, regressions, new_paths) ->
      print (Printf.sprintf "Melange baseline: %d files, %d regressions, %d newly passing"
               (Path_set.cardinal old_paths) (List.length regressions) (Path_set.cardinal new_paths));
      List.iter (fun (path, status, error) ->
          print (join "" [|"REGRESSION "; path; ": "; status; ": "; error|])) regressions;
      Path_set.iter (fun path -> print (join "" [|"NEW PASS "; path|])) new_paths;
      if regressions = [] then 0 else 1
