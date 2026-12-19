(* SPDX-License-Identifier: MIT *)

type path
type markdown
type token
type environment
type reference
type html_parser
type regexp_match
type url
type parser
type arguments
type slice
type 'a iterator
type 'a set
type ('key, 'value) dict

external truthy : 'a -> bool = "bool" [@@py.module "builtins"]
external is_none : 'a -> none:unit -> bool = "is_" [@@py.module "operator"]
external equal : 'a -> 'a -> bool = "eq" [@@py.module "operator"]
external contains : 'a -> 'b -> bool = "contains" [@@py.module "operator"]
external iter : 'a array -> 'a iterator = "iter" [@@py.module "builtins"]
external to_array : 'a iterator -> 'a array = "list" [@@py.module "builtins"]
external next : 'a iterator -> default:unit -> 'a = "next" [@@py.module "builtins"]
external make_set : 'a array -> 'a set = "set" [@@py.module "builtins"]
external add : 'a set -> 'a -> unit = "add" [@@py.send]
external make_dict : unit -> ('key, 'value) dict = "dict" [@@py.module "builtins"]
external lookup : ('key, 'value) dict -> 'key -> 'value = "getitem" [@@py.module "operator"]
external store : ('key, 'value) dict -> 'key -> 'value -> unit = "setitem" [@@py.module "operator"]
external as_text : 'a -> string = "str" [@@py.module "builtins"]
external print : string -> unit = "print" [@@py.module "builtins"]

external join : string -> string array -> string = "join" [@@py.send]
external lower : string -> string = "lower" [@@py.send]
external starts_with : string -> string -> bool = "startswith" [@@py.send]
external ends_with : string -> string -> bool = "endswith" [@@py.send]
external category : string -> string = "category" [@@py.module "unicodedata"]
external replace : string -> string -> string -> string = "replace" [@@py.send]
external characters : string -> string array = "list" [@@py.module "builtins"]

external make_markdown : string -> markdown = "MarkdownIt" [@@py.module "markdown_it"]
external set_validate_link : markdown -> (string -> bool) -> unit = "validateLink" [@@py.set]
external parse : markdown -> string -> environment -> token array = "parse" [@@py.send]
external make_environment : unit -> environment = "dict" [@@py.module "builtins"]
external references : environment -> string -> (string, reference) dict -> (string, reference) dict =
  "get" [@@py.send]
external values : ('key, 'value) dict -> 'value iterator = "values" [@@py.send]
external reference_href : reference -> string -> string = "getitem" [@@py.module "operator"]
external kind : token -> string = "type" [@@py.get]
external children : token -> token array = "children" [@@py.get]
external content : token -> string = "content" [@@py.get]
external attr_get : token -> string -> string = "attrGet" [@@py.send]

external make_html_parser : unit -> html_parser = "HTMLParser" [@@py.module "html.parser"]
external set_starttag : html_parser -> (string -> (string * string) array -> unit) -> unit =
  "handle_starttag" [@@py.set]
external feed : html_parser -> string -> unit = "feed" [@@py.send]
external close : html_parser -> unit = "close" [@@py.send]
external regex_match : string -> string -> regexp_match = "match" [@@py.module "re"]
external regex_find : string -> string -> regexp_match iterator = "finditer" [@@py.module "re"]
external match_group : regexp_match -> int -> string = "group" [@@py.send]

external make_path : string -> path = "Path" [@@py.module "pathlib"]
external join_path : path -> string -> path = "joinpath" [@@py.send]
external resolve : path -> path = "resolve" [@@py.send]
external parent : path -> path = "parent" [@@py.get]
external suffix : path -> string = "suffix" [@@py.get]
external exists : path -> bool = "exists" [@@py.send]
external is_file : path -> bool = "is_file" [@@py.send]
external relative_to : path -> path -> path = "relative_to" [@@py.send]
external is_relative_to : path -> path -> bool = "is_relative_to" [@@py.send]
external read_text : path -> string -> string = "read_text" [@@py.send]
external walk : path -> (string * string array * string array) iterator = "walk" [@@py.module "os"]
external full_slice : stop:unit -> slice = "slice" [@@py.module "builtins"]
external replace_slice : 'a array -> slice -> 'a array -> unit = "setitem" [@@py.module "operator"]
external sorted : path array -> path array = "sorted" [@@py.module "builtins"]

external unquote : string -> string = "unquote" [@@py.module "urllib.parse"]
external urlsplit : string -> url = "urlsplit" [@@py.module "urllib.parse"]
external scheme : url -> string = "scheme" [@@py.get]
external netloc : url -> string = "netloc" [@@py.get]
external url_path : url -> string = "path" [@@py.get]
external fragment : url -> string = "fragment" [@@py.get]

external make_parser : unit -> parser = "ArgumentParser" [@@py.module "argparse"]
external set_description : parser -> string -> unit = "description" [@@py.set]
external add_path_argument : parser -> string -> path -> unit =
  "add_path_argument" [@@py.module "check_doc_links"]
external parse_args : parser -> arguments = "parse_args" [@@py.send]
external root_arg : arguments -> path = "root" [@@py.get]

let parse_markdown text =
  let md = make_markdown "commonmark" in
  (* Let the checker classify destinations that MarkdownIt would suppress. *)
  set_validate_link md (fun _ -> true);
  let env = make_environment () in
  parse md text env, env

let child_tokens token =
  let tokens = children token in
  if truthy tokens then tokens else [||]

let rec visit_tokens visit tokens =
  Array.iter (fun token ->
    visit token;
    let children = child_tokens token in
    if Array.length children > 0 then visit_tokens visit children
  ) tokens

let walk_tokens tokens =
  let found = ref [] in
  visit_tokens (fun token -> found := token :: !found) tokens;
  iter (Array.of_list (List.rev !found))

let rec heading_text tokens =
  let parts = Array.map (fun token ->
    match kind token with
    | "text" | "code_inline" -> content token
    | "softbreak" | "hardbreak" -> " "
    | "image" -> heading_text (child_tokens token)
    | _ -> ""
  ) tokens in
  join "" parts

let heading_slugs text =
  let tokens, _ = parse_markdown text in
  let seen = make_set [||] in
  Array.iteri (fun index token ->
    if equal (kind token) "heading_open" then (
      let heading = lower (heading_text (child_tokens tokens.(index + 1))) in
      (* GFM keeps Unicode letters, numbers, and marks in addition to " _-". *)
      let kept = Array.map (fun char ->
        if contains " _-" char || contains "LNM" (String.sub (category char) 0 1)
        then char
        else ""
      ) (characters heading) in
      let base = replace (join "" kept) " " "-" in
      let rec unique slug n =
        if contains seen slug then
          let next = n + 1 in
          unique (join "" [|base; "-"; string_of_int next|]) next
        else slug
      in
      add seen (unique base 0)
    )
  ) tokens;
  seen

let html_destinations emit text =
  let handle_starttag tag attrs =
    let wanted =
      if equal tag "a" then Some "href"
      else if equal tag "img" then Some "src"
      else None
    in
    Option.iter (fun wanted ->
      Array.iter (fun (key, value) ->
        if equal key wanted && not (is_none value ~none:()) then emit value
      ) attrs
    ) wanted
  in
  (* HTMLParser defaults to convert_charrefs=True. Its callbacks can be
     replaced on the instance, including for self-closing tags. *)
  let parser = make_html_parser () in
  set_starttag parser handle_starttag;
  feed parser text;
  close parser

let destinations text =
  let tokens, env = parse_markdown text in
  let found = ref [] in
  let seen = make_set [||] in
  let emit link =
    if not (contains seen link) then (
      add seen link;
      found := link :: !found
    )
  in
  let references = references env "references" (make_dict ()) in
  Array.iter (fun entry -> emit (reference_href entry "href"))
    (to_array (values references));
  visit_tokens (fun token ->
    match kind token with
    | "link_open" -> emit (attr_get token "href")
    | "image" -> emit (attr_get token "src")
    | "html_block" | "html_inline" -> html_destinations emit (content token)
    | "text" ->
        (* CommonMark does not recognize path autolinks and can unescape the
           first pair of backslashes in a UNC path. *)
        Array.iter (fun matched ->
          let value = match_group matched 1 in
          if truthy (regex_match {|[A-Za-z]:[\\/]|/[^/]*/|\\|} value)
          then emit value
        ) (to_array (regex_find {|<([^<>\s]+)>|} (content token)))
    | _ -> ()
  ) tokens;
  iter (Array.of_list (List.rev !found))

let excluded_directories =
  make_set [|"_opam"; "_build"; ".venv"; "venv"; ".git"; ".pytest_cache";
             "__pycache__"; "node_modules"; "dist"|]

let markdown_files root =
  let entries = walk root in
  let rec collect files =
    let entry = next entries ~default:() in
    if is_none entry ~none:() then files
    else
      let directory, directories, names = entry in
      let directory = make_path directory in
      let include_directory name =
        not (contains excluded_directories name
             || (equal directory root && equal name "compiler"))
      in
      (* os.walk reads this same list before descending into the next entry. *)
      let kept = List.filter include_directory (Array.to_list directories) in
      replace_slice directories (full_slice ~stop:()) (Array.of_list kept);
      let files = Array.fold_left (fun files name ->
        if ends_with name ".md" then join_path directory name :: files else files
      ) files names in
      collect files
  in
  let files = collect [] in
  (* The provenance document is project-maintained. *)
  let upstream = join_path root "compiler/UPSTREAM.md" in
  let files = if is_file upstream then upstream :: files else files in
  sorted (Array.of_list files)

let check root =
  let root = resolve root in
  let cache = make_dict () in
  let files = markdown_files root in
  let errors = ref [] in
  let report source message link =
    (* Join using Python text so filenames with surrogate escapes survive. *)
    let error = join ": " [|as_text (relative_to source root); message; link|] in
    errors := error :: !errors
  in
  let check_link source link =
    let decoded = unquote link in
    let url = urlsplit link in
    if starts_with link "//" && not (starts_with link "///")
       && truthy (netloc url) && not (contains decoded "\\")
    then ()
    else if truthy (regex_match {|(?i)(file:|[\\/]|[a-z]:[\\/])|} decoded) then
      report source "local machine link" link
    else if truthy (scheme url) || truthy (netloc url) then ()
    else
      let path = url_path url in
      let target =
        if truthy path then resolve (join_path (parent source) (unquote path)) else source
      in
      if not (is_relative_to target root) then report source "link escapes repository" link
      else if not (exists target) then report source "missing file" link
      else
        let fragment = fragment url in
        if truthy fragment && equal (lower (suffix target)) ".md" then (
          if not (contains cache target) then
            store cache target (heading_slugs (read_text target "utf-8"));
          if not (contains (lookup cache target) (unquote fragment)) then
            report source "missing anchor" link
        )
  in
  Array.iter (fun source ->
    Array.iter (check_link source) (to_array (destinations (read_text source "utf-8")))
  ) files;
  files, Array.of_list (List.rev !errors)

let description = {|Check local Markdown destinations and GitHub heading fragments (no network).

Scan project documentation, excluding the unchanged vendored compiler. Code
fences, code spans and HTML comments do not contain documentation links.
|}

let main root =
  let parser = make_parser () in
  set_description parser description;
  add_path_argument parser "--root" root;
  let files, errors = check (root_arg (parse_args parser)) in
  Array.iter print errors;
  print (Printf.sprintf "Documentation links: %d Markdown files, %d errors"
           (Array.length files) (Array.length errors));
  Array.length errors > 0
