(* SPDX-License-Identifier: MIT *)

type obj
type path
type 'a iterable
type regexp_match
type bounds
type parser
type arguments
type stream

external str_type : obj = "str" [@@py.module "builtins"]
external dict_type : obj = "dict" [@@py.module "builtins"]
external list_type : obj = "list" [@@py.module "builtins"]
external set_of_array : 'a array -> obj = "set" [@@py.module "builtins"]
external int_type : obj = "int" [@@py.module "builtins"]
external float_type : obj = "float" [@@py.module "builtins"]
external isinstance : obj -> obj -> bool = "isinstance" [@@py.module "builtins"]
external type_of : obj -> obj = "type" [@@py.module "builtins"]
external identical : 'a -> 'a -> bool = "is_" [@@py.module "operator"]
external equal : 'a -> 'b -> bool = "eq" [@@py.module "operator"]
external less : 'a -> 'b -> bool = "lt" [@@py.module "operator"]
external contains : 'a -> 'b -> bool = "contains" [@@py.module "operator"]
external truthy : 'a -> bool = "bool" [@@py.module "builtins"]
external repr : 'a -> string = "repr" [@@py.module "builtins"]
external exception_text : Py.Exn.t -> string = "str" [@@py.module "builtins"]
external print : string -> unit = "print" [@@py.module "builtins"]
external value_error : string -> Py.Exn.t = "ValueError" [@@py.module "builtins"]
external finite : obj -> bool = "isfinite" [@@py.module "math"]
external as_string : obj -> string = "%identity"
external as_array : obj -> obj array = "%identity"
external iterable : obj -> obj iterable = "%identity"
external as_path : obj -> path = "%identity"
external to_array : 'a iterable -> 'a array = "list" [@@py.module "builtins"]
external item : obj -> string -> obj = "getitem" [@@py.module "operator"]
external get : obj -> string -> obj = "get" [@@py.send]

external path : string -> path = "Path" [@@py.module "pathlib"]
external pure_path : string -> path = "PurePosixPath" [@@py.module "pathlib"]
external join_path : path -> string -> path = "joinpath" [@@py.send]
external relative_to : path -> path -> path = "relative_to" [@@py.send]
external as_posix : path -> string = "as_posix" [@@py.send]
external glob : path -> string -> path iterable = "glob" [@@py.send]
external is_file : path -> bool = "is_file" [@@py.send]
external is_absolute : path -> bool = "is_absolute" [@@py.send]
external parts : path -> string array = "parts" [@@py.get]
external parent : path -> path = "parent" [@@py.get]
external read_text : path -> string = "read_text" [@@py.send]
external write_text : path -> string -> int = "write_text" [@@py.send]
external open_text : path -> string -> stream = "open" [@@py.send]
external write : stream -> string -> int = "write" [@@py.send]
external close : stream -> unit = "close" [@@py.send]
external mkdir_parents : path -> unit = "mkdir_parents" [@@py.module "suite_report"]

(* Keep Python text in code points when inspecting foreign strings. JSON
   permits lone surrogates, including values OCaml byte operations cannot encode. *)
external length : 'a -> int = "len" [@@py.module "builtins"]
external slice_bounds : int -> int -> bounds = "slice" [@@py.module "builtins"]
external slice_text : string -> bounds -> string = "getitem" [@@py.module "operator"]
external starts_with : string -> string -> bool = "startswith" [@@py.send]
external ends_with : string -> string -> bool = "endswith" [@@py.send]
external strip : string -> string = "strip" [@@py.send]
external strip_chars : string -> string -> string = "strip" [@@py.send]
external split : string -> string -> string array = "split" [@@py.send]
external split_words : string -> string array = "split" [@@py.send]
external replace : string -> string -> string -> string = "replace" [@@py.send]
external join : string -> string array -> string = "join" [@@py.send]
external encode : string -> string -> int iterable = "encode" [@@py.send]
external regex_search : string -> string -> regexp_match = "search" [@@py.module "re"]
external regex_find : string -> string -> regexp_match iterable = "finditer" [@@py.module "re"]
external regex_replace : string -> string -> string -> string = "sub" [@@py.module "re"]
external regex_sub : string -> (regexp_match -> string) -> string -> string = "sub" [@@py.module "re"]
external matched : regexp_match -> string = "group" [@@py.send]
external group : regexp_match -> string -> string = "group" [@@py.send]
external start : regexp_match -> int = "start" [@@py.send]
external stop : regexp_match -> int = "end" [@@py.send]
external group_start : regexp_match -> string -> int = "start" [@@py.send]
external group_stop : regexp_match -> string -> int = "end" [@@py.send]

external load_json : string -> obj = "loads" [@@py.module "json"]
external load_toml : string -> obj = "loads" [@@py.module "tomllib"]
external getenv : string -> obj = "getenv" [@@py.module "os"]
external make_parser : unit -> parser = "ArgumentParser" [@@py.module "argparse"]
external set_description : parser -> string -> unit = "description" [@@py.set]
external add_path_argument : parser -> string -> obj -> unit =
  "add_path_argument" [@@py.module "suite_report"]
external add_switch : parser -> string -> unit = "add_switch" [@@py.module "suite_report"]
external parse_args : parser -> arguments = "parse_args" [@@py.send]
external results_arg : arguments -> path = "results" [@@py.get]
external blackbox_arg : arguments -> obj = "blackbox_results" [@@py.get]
external classification_arg : arguments -> path = "classification" [@@py.get]
external output_arg : arguments -> path = "output" [@@py.get]
external summary_arg : arguments -> obj = "summary_file" [@@py.get]
external github_arg : arguments -> bool = "github_step_summary" [@@py.get]
external parser_exit : parser -> int -> string -> unit = "exit" [@@py.send]
external is_input_error : Py.Exn.t -> bool = "is_input_error" [@@py.module "suite_report"]
external path_object : path -> obj = "%identity"

let concat = join ""
let lines parts = join "\n" (Array.of_list parts)
let sub text first last = slice_text text (slice_bounds first last)
let from text first = slice_text text (slice_bounds first (length text))
let null = load_json "null"
let invalid message = raise (Py.Exn.Error (value_error message))
let compare_python a b = if equal a b then 0 else if less a b then -1 else 1

module Text_order = struct
  type t = string
  let compare = compare_python
end

module Text_map = Map.Make (Text_order)
module Text_set = Set.Make (Text_order)
module Path_set = Set.Make (struct
  type t = path
  let compare = compare_python
end)

let has_parent parsed = Array.exists (equal "..") (parts parsed)

type entry = { name : string; status : string; row : obj }

let entries_by_path entries statuses label =
  if not (isinstance entries list_type) then invalid (label ^ " must be a list");
  let seen = ref Text_set.empty in
  let indexed = Array.map (fun row ->
      if not (isinstance row dict_type) then invalid ("invalid " ^ label ^ " entry");
      let raw_path = get row "path" in
      let name = as_string raw_path in
      if not (isinstance raw_path str_type) || not (truthy name) || contains name "\\"
         || (let parsed = pure_path name in is_absolute parsed || has_parent parsed)
      then invalid (concat [|"invalid repository path in "; label; ": "; repr raw_path|]);
      if Text_set.mem name !seen then invalid (concat [|"duplicate "; label; " path: "; name|]);
      let status = get row "status" in
      if not (List.exists (equal status) statuses) then
        invalid (concat [|"invalid "; label; " status for "; name; ": "; repr status|]);
      seen := Text_set.add name !seen;
      { name; status = as_string status; row })
    (as_array entries) in
  indexed, !seen

let diagnostic root text =
  let prefix = concat [|root; "/"|] in
  let normalize_path name =
    if starts_with name prefix then from name (length prefix) else "<absolute-path>" in
  let filesystem_path ~known_root name =
    let components = split (from name 1) "/" in
    starts_with name "/" && Array.length components >= 2
    && not (truthy (regex_search {|[:;,<>\r\n]|} name))
    && Array.for_all (fun part -> truthy part && equal part (strip part)) components
    && ((known_root && starts_with name prefix)
        || (let word part = truthy (regex_search {|\w|} part) in
            Array.exists word components
            && Array.for_all (fun part -> equal part "." || equal part ".." || word part)
                 components)) in
  let segment = {|[^\s/"'`()\[\]{}<>,;:]+|} in
  let unquoted = {|(?<![^\s"'(:])/(?:|} ^ segment ^ "/)+" ^ segment in
  (* Match quoted URLs as complete tokens. Their slashes never start a path. *)
  let quoted = {|(?P<quote>["'])(?P<content>(?:/|[A-Za-z][A-Za-z0-9+.-]*://)(?:\\.|(?!(?P=quote))[^\\\r\n])*)(?P=quote)|} in
  (* Explicit locations can contain punctuation the token heuristic excludes. *)
  let location = {|\bFile\s+(?P<loc_quote>["'])(?P<loc_content>(?:\\.|(?!(?P=loc_quote))[^\\\r\n])+)(?P=loc_quote)(?=\s*,\s*lines?\s+\d+\b)|} in
  let decode quote content = regex_replace (concat [|{|\\([\\|}; quote; "])"|]) {|\1|} content in
  let escape quote content = replace (replace content "\\" "\\\\") quote (concat [|"\\"; quote|]) in
  let normalize_unquoted m =
    let name = matched m in
    if filesystem_path ~known_root:false name then normalize_path name else name in
  let normalize m =
    let quote = group m "quote" in
    if not (truthy quote) then normalize_unquoted m
    else
      let content = group m "content" in
      if not (starts_with content "/") then matched m
      else
        let name = decode quote content in
        let content =
          if filesystem_path ~known_root:true name then escape quote (normalize_path name)
          else regex_sub unquoted normalize_unquoted content in
        concat [|quote; content; quote|] in
  let normalize_text = regex_sub (quoted ^ "|" ^ unquoted) normalize in
  let cursor = ref 0 in
  let pieces = ref [] in
  Array.iter (fun m ->
      let first = start m in
      let before = normalize_text (sub text !cursor first) in
      let header = matched m in
      let quote = group m "loc_quote" in
      let name = decode quote (group m "loc_content") in
      let header =
        if starts_with name "/" then
          let content = escape quote (normalize_path name) in
          let left = group_start m "loc_content" - first in
          let right = group_stop m "loc_content" - first in
          concat [|sub header 0 left; content; from header right|]
        else header in
      pieces := header :: before :: !pieces;
      cursor := stop m)
    (to_array (regex_find location text));
  let tail = normalize_text (from text !cursor) in
  concat (Array.of_list (List.rev (tail :: !pieces)))

let inline_code text =
  let text = regex_replace {|\r\n?|\n|} " " text in
  let longest = Array.fold_left (fun n m -> max n (length (matched m))) 0
      (to_array (regex_find "`+" text)) in
  let fence = String.make (longest + 1) '`' in
  let text =
    if starts_with text "`" || ends_with text "`"
       || (starts_with text " " && ends_with text " " && truthy (strip_chars text " "))
    then concat [|" "; text; " "|] else text in
  concat [|fence; text; fence|]

let cell text =
  List.fold_left (fun text (source, entity) -> replace text source entity)
    (join " " (split_words text))
    ["&", "&amp;"; "<", "&lt;"; ">", "&gt;"; "\"", "&quot;"; "'", "&#x27;";
     "|", "&#124;"; "`", "&#96;"]

let quote_path name =
  let bytes = to_array (encode name "utf-8") in
  let quoted = Buffer.create (Array.length bytes) in
  let hex = "0123456789ABCDEF" in
  Array.iter (fun byte ->
      match Char.chr byte with
      | ('a' .. 'z' | 'A' .. 'Z' | '0' .. '9' | '_' | '.' | '-' | '~' | '/') as c ->
          Buffer.add_char quoted c
      | _ ->
          Buffer.add_char quoted '%';
          Buffer.add_char quoted hex.[byte lsr 4];
          Buffer.add_char quoted hex.[byte land 15])
    bytes;
  Buffer.contents quoted

let link name =
  let label = replace (replace (replace (cell name) "[" "&#91;") "]" "&#93;") "\\" "&#92;" in
  concat [|"["; label; "](../"; quote_path name; ")"|]

let inventory_at root =
  let directory = join_path root "tests/blackbox-py" in
  let manifest = load_json (read_text (join_path directory "manifest.json")) in
  let entries = to_array (iterable (item manifest "tests")) in
  let names = Array.map (fun row -> item row "path") entries in
  let actual = Array.map (fun file -> as_posix (relative_to file root))
      (to_array (glob directory "*.t")) in
  let names_set = set_of_array names in
  if Array.length names <> length names_set || not (equal names_set (set_of_array actual))
  then invalid "blackbox manifest coverage mismatch or duplicate";
  Array.iter (fun row ->
      let upstream = item row "upstream" in
      if not (identical upstream null) then (
        let source = as_string upstream in
        if not (starts_with source "compiler/test/blackbox-tests/")
           || has_parent (path source) || not (is_file (join_path root source))
        then invalid "invalid blackbox upstream source"))
    entries;
  Array.sort (fun a b -> Text_order.compare (as_string (item a "path")) (as_string (item b "path"))) entries;
  entries

let blackbox_inventory root = inventory_at (path root)

let blackbox_section root results =
  if not (isinstance results dict_type) then invalid "invalid blackbox schema_version";
  let schema = get results "schema_version" in
  if not (identical (type_of schema) int_type && equal schema 1)
  then invalid "invalid blackbox schema_version";
  let rows, paths = entries_by_path (get results "results") ["pass"; "fail"] "blackbox results" in
  let expected = Array.fold_left (fun acc row ->
      Text_map.add (as_string (item row "path")) (item row "upstream") acc)
      Text_map.empty (inventory_at root) in
  if Text_map.cardinal expected <> Text_set.cardinal paths
     || not (Text_map.for_all (fun name _ -> Text_set.mem name paths) expected)
  then invalid "blackbox coverage mismatch: missing or extra results";
  let passed = Array.fold_left (fun passed {name; status; row} ->
      let duration = get row "duration_ms" in
      let code = get row "exit_code" in
      let duration_type = type_of duration in
      let is_float = identical duration_type float_type in
      if not (equal (get row "upstream") (Text_map.find name expected))
         || not (contains row "upstream")
         || not (identical duration_type int_type || is_float)
         || less duration 0 || (is_float && not (finite duration))
         || not (identical (type_of code) int_type)
         || (equal code 0 <> (status = "pass"))
      then invalid (concat [|"invalid blackbox result: "; name|]);
      if status = "pass" then passed + 1 else passed) 0 rows in
  let total = Array.length rows in
  let header = ["## Ported Python blackbox tests"; "";
    "Excluded from the Melange applicable 70% pass-rate calculation and test total."; "";
    Printf.sprintf "Total: %d; pass: %d; fail: %d." total passed (total - passed); "";
    "| Test | Upstream source | Status |"; "| --- | --- | --- |"] in
  Array.sort (fun a b -> Text_order.compare a.name b.name) rows;
  let table = Array.fold_left (fun acc {name; status; row} ->
      let upstream = item row "upstream" in
      let source = if truthy upstream then link (as_string upstream)
        else "MIT Python regression (no pinned upstream source)" in
      concat [|"| "; link name; " | "; source; " | "; status; " |"|] :: acc)
    (List.rev header) rows in
  lines (List.rev ("" :: table))

let statuses = ["pass"; "compile_error"; "execution_error"; "timeout"]

let add_group key entry groups =
  Text_map.update key (function
    | None -> Some [entry]
    | Some entries -> Some (entry :: entries)) groups

let group_lines heading render_entry groups =
  let ordered = Text_map.fold (fun key entries acc ->
      (key, List.length entries, entries) :: acc) groups [] in
  let ordered = List.sort (fun (a, n, _) (b, m, _) ->
      if n = m then Text_order.compare a b else Int.compare m n) ordered in
  if ordered = [] then ["None."; ""]
  else
    List.concat_map (fun (key, count, entries) ->
        let title = concat [|"### "; heading key; " ("; string_of_int count; ")"|] in
        let entries = List.sort (fun (a, _) (b, _) -> Text_order.compare a b) entries in
        title :: "" :: List.rev ("" :: List.rev_map render_entry entries)) ordered

let render root results classification blackbox =
  let files, _ = entries_by_path (item classification "files")
      ["applicable"; "skip"; "support"] "classification" in
  let rows, result_paths = entries_by_path (item results "results") statuses "results" in
  let applicable = Array.fold_left (fun names entry ->
      if entry.status = "applicable" then Text_set.add entry.name names else names)
      Text_set.empty files in
  let missing = Text_set.diff applicable result_paths in
  let extra = Text_set.diff result_paths applicable in
  if not (Text_set.is_empty missing && Text_set.is_empty extra) then (
    let describe paths = repr (Array.of_list (Text_set.elements paths)) in
    invalid (concat [|"coverage mismatch: missing="; describe missing; " extra="; describe extra|]));
  let support = ref 0 and skipped = ref 0 and skips = ref Text_map.empty in
  Array.iter (fun {name; status; row} ->
      match status with
      | "support" -> incr support
      | "skip" ->
          incr skipped;
          let category = get row "reason_category" in
          if not (isinstance category str_type && truthy category)
          then invalid (concat [|"missing skip reason_category: "; name|]);
          skips := add_group (as_string category) (name, ()) !skips
      | _ -> ()) files;
  let passed = ref 0 and compile_errors = ref 0 and execution_errors = ref 0
  and timeouts = ref 0 and failures = ref Text_map.empty in
  Array.iter (fun {name; status; row} ->
      let phase = get row "phase" in
      let pass = status = "pass" in
      if not (if pass then equal phase "done" else equal phase "compile" || equal phase "execute")
      then invalid (concat [|"invalid phase for "; name; ": "; repr phase|]);
      if (status = "compile_error" && not (equal phase "compile"))
         || (status = "execution_error" && not (equal phase "execute"))
      then invalid (concat [|"status/phase mismatch: "; name|]);
      if pass then incr passed
      else (
        let error = get row "first_error" in
        if not (isinstance error str_type && truthy (strip (as_string error)))
        then invalid (concat [|"missing first_error: "; name|]);
        let message = diagnostic root (as_string error) in
        failures := add_group message (name, (status, as_string phase)) !failures;
        match status with
        | "compile_error" -> incr compile_errors
        | "execution_error" -> incr execution_errors
        | _ -> incr timeouts))
    rows;
  let n = Array.length rows in
  let failed = !compile_errors + !execution_errors + !timeouts in
  let rate = if n = 0 then "0.00%"
    else Printf.sprintf "%.2f%%" (100. *. float_of_int !passed /. float_of_int n) in
  let summary = Printf.sprintf "applicable=%d pass=%d (%s) fail=%d skip=%d"
      n !passed rate failed !skipped in
  let count label n = Printf.sprintf "| %s | %d |" label n in
  let compact = lines [summary; ""; "| Metric | Count |"; "| --- | ---: |";
    count "Applicable" n; count "Pass" !passed; "| Pass rate | " ^ rate ^ " |";
    count "Fail" failed; count "Compile error" !compile_errors;
    count "Execution error" !execution_errors; count "**Timeout**" !timeouts;
    count "Skip" !skipped; count "Test total (applicable + skip)" (n + !skipped);
    count "Support (excluded from test totals)" !support; ""] in
  let report_start = ["<!-- SPDX-License-Identifier: MIT -->"; "# Melange suite test dashboard"; "";
    compact; "Pass rate is pass / applicable × 100. Skips and support files are excluded from that denominator.";
    ""; "## Failures grouped by first_error"; ""] in
  let failure_lines = group_lines inline_code (fun (name, (status, phase)) ->
      let label = if status = "timeout" then "**TIMEOUT**" else status in
      concat [|"- "; link name; " — "; label; " / "; phase|]) !failures in
  let skip_lines = group_lines cell (fun (name, ()) -> concat [|"- "; link name|]) !skips in
  let compact, blackbox_lines =
    if identical blackbox null then compact, []
    else
      let section = blackbox_section (path root) blackbox in
      concat [|compact; "\n"; section|], [section; ""] in
  let reproduce = ["## Reproduce"; ""; "Run from the repository root with the project opam environment active:"; "";
    "```sh"; "python3 scripts/run_blackbox_py.py"; "python3 scripts/run_melange_suite.py";
    "python3 scripts/suite_report.py --blackbox-results _build/melange-suite/blackbox-results.json";
    "```"; ""] in
  let report = lines (List.concat [report_start; failure_lines;
    ["## Skips grouped by reason category"; ""]; skip_lines; blackbox_lines; reproduce]) in
  summary, compact, report

let append path text =
  let stream = open_text path "a" in
  match write stream text with
  | _ -> close stream
  | exception error -> close stream; raise error

let main root =
  let parser = make_parser () in
  let root_path = path root in
  let default name = path_object (join_path root_path name) in
  set_description parser "Validate a full Melange suite run and publish deterministic test counts.";
  add_path_argument parser "--results" (default "_build/melange-suite/results.json");
  add_path_argument parser "--blackbox-results" null;
  add_path_argument parser "--classification" (default "tests/melange-suite/classification.toml");
  add_path_argument parser "--output" (default "docs/test-dashboard.md");
  add_path_argument parser "--summary-file" null;
  add_switch parser "--github-step-summary";
  let args = parse_args parser in
  let published =
    try
      let results = load_json (read_text (results_arg args)) in
      let classification = load_toml (read_text (classification_arg args)) in
      let blackbox = blackbox_arg args in
      let blackbox = if truthy blackbox then load_json (read_text (as_path blackbox)) else null in
      let summary, compact, report = render root results classification blackbox in
      let summary_file = summary_arg args in
      let destinations =
        if truthy summary_file then Path_set.singleton (as_path summary_file) else Path_set.empty in
      let github = getenv "GITHUB_STEP_SUMMARY" in
      if github_arg args && not (truthy github) then
        invalid "--github-step-summary requires GITHUB_STEP_SUMMARY";
      let destinations =
        if truthy github then Path_set.add (path (as_string github)) destinations else destinations in
      let output = output_arg args in
      mkdir_parents (parent output);
      ignore (write_text output report);
      Path_set.iter (fun target -> append target (concat [|compact; "\n"|])) destinations;
      Ok summary
    (* Keep Python code points through stderr's backslash escaping. *)
    with Py.Exn.Error error when is_input_error error -> Error (exception_text error)
  in
  match published with
  | Ok summary -> print summary; 0
  | Error message -> parser_exit parser 2 (concat [|"suite report: "; message; "\n"|]); 2
