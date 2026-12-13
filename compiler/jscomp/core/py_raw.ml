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

(* SPDX-License-Identifier: LGPL-2.1-or-later *)
open Melange_compiler_libs

let fail loc message = Location.raise_errorf ~loc "py.raw: %s" message
let multiline loc = fail loc "string literals spanning physical lines are not supported in v0.1.0"
(* Treat UTF-8 bytes as identifier constituents, so a keyword is recognized
   only as an entire token. Full Python identifier validity is left to Python. *)
let ident = function
  | 'a'..'z' | 'A'..'Z' | '_' | '0'..'9' -> true
  | c -> Char.code c >= 128

type lexical = {
  masked : string;
  strings : (int * int) list;
  field_words : (int * string) list;
}

(* Mask tokens only for structural checks. Emission always uses the original
   bytes. Replacement fields recurse into the lexer (PEP 701), including format
   specifications and nested literals with the same quote as the outer token.
   Field identifiers remain separately visible to containment checks at their
   source offsets, even though literal text is masked for structural checks. *)
let lexical ~loc code =
  let n = String.length code in
  let masked = Bytes.of_string code in
  let strings = ref [] and field_words = ref [] in
  let at i c = i < n && code.[i] = c in
  let erase a b = for i = a to b - 1 do
    if code.[i] <> '\n' && code.[i] <> '\r' then Bytes.set masked i ' '
  done in
  let rec literal start q formatted =
    let quote = code.[q] in
    if at (q+1) quote && at (q+2) quote then
      fail loc "triple-quoted string literals are not supported in v0.1.0";
    let rec text i =
      if i >= n then fail loc "unterminated string literal";
      match code.[i] with
      | '\n' | '\r' -> multiline loc
      | '\\' ->
          if i+1 < n && (at (i+1) '\n' || at (i+1) '\r') then multiline loc;
          text (if formatted && (at (i+1) '{' || at (i+1) '}') then i+1 else i+2)
      | c when c = quote -> i+1
      | '{' when formatted ->
          if at (i+1) '{' then text (i+2) else text (field (i+1) [])
      | _ -> text (i+1)
    and field i stack =
      if i >= n then fail loc "unclosed replacement field";
      match code.[i] with
      | '\n' | '\r' -> multiline loc
      | '\'' | '"' -> field (literal i i false) stack
      | '#' ->
          let j = comment i in
          if j < n then multiline loc else fail loc "unclosed replacement field"
      | c when ident c ->
          let j = word i in
          if j < n && (at j '\'' || at j '"') && prefix i j then
            field (literal i j (formatted_prefix i j)) stack
          else (
            field_words := (i, String.sub code i (j-i)) :: !field_words;
            field j stack)
      | '(' | '[' | '{' as c -> field (i+1) (c::stack)
      | '}' when stack = [] -> i+1
      | ')' | ']' | '}' ->
          let opening = match code.[i] with ')' -> '(' | ']' -> '[' | _ -> '{' in
          (match stack with x::rest when x = opening -> field (i+1) rest
           | _ -> fail loc "incompatible replacement-field delimiters")
      | ':' when stack = [] -> format (i+1)
      | _ -> field (i+1) stack
    and format i =
      if i >= n then fail loc "unclosed format specification";
      match code.[i] with
      | '\n' | '\r' -> multiline loc
      | '{' -> format (field (i+1) [])
      | '}' -> i+1
      | _ -> format (i+1)
    in
    let stop = text (q+1) in
    erase start stop;
    Bytes.set masked start '0';
    strings := (start, stop) :: !strings;
    stop
  and comment i =
    if i < n && code.[i] <> '\n' && code.[i] <> '\r' then comment (i+1) else i
  and word i = if i < n && ident code.[i] then word (i+1) else i
  and prefix a b =
    List.mem (String.lowercase_ascii (String.sub code a (b-a)))
      ["r"; "u"; "b"; "f"; "t"; "br"; "rb"; "fr"; "rf"; "tr"; "rt"]
  and formatted_prefix a b =
    let p = String.lowercase_ascii (String.sub code a (b-a)) in
    String.contains p 'f' || String.contains p 't'
  in
  let rec scan i = if i < n then
    match code.[i] with
    | '#' -> let j = comment i in erase i j; scan j
    | '\'' | '"' -> scan (literal i i false)
    | c when ident c ->
        let j = word i in
        if j < n && (at j '\'' || at j '"') && prefix i j then
          scan (literal i j (formatted_prefix i j))
        else scan j
    | _ -> scan (i+1)
  in
  scan 0;
  { masked = Bytes.to_string masked; strings = !strings; field_words = !field_words }

let delimiters ~loc text =
  let stack = ref [] in
  let depths = Array.make (String.length text) 0 in
  String.iteri (fun i c ->
    depths.(i) <- List.length !stack;
    match c with
    | '(' | '[' | '{' -> stack := c :: !stack
    | ')' | ']' | '}' ->
        let opening = match c with ')' -> '(' | ']' -> '[' | _ -> '{' in
        (match !stack with x::xs when x = opening -> stack := xs
         | _ -> fail loc "incompatible expression delimiters")
    | _ -> ()) text;
  if !stack <> [] then fail loc "unclosed expression delimiter";
  depths

let words text =
  String.map (fun c -> if ident c then c else ' ') text
  |> String.split_on_char ' ' |> List.filter (fun s -> s <> "")

(* Physical-line string validation must run on decoded bytes first. Once it
   succeeds, all physical line endings are outside strings and can be normalized.
   Re-lexing keeps all token offsets in the normalized source coordinate space. *)
let prepare ~loc code =
  ignore (lexical ~loc code);
  let b = Buffer.create (String.length code) in
  let rec loop i =
    if i < String.length code then
      if code.[i] = '\r' then (
        Buffer.add_char b '\n';
        loop (if i+1 < String.length code && code.[i+1] = '\n' then i+2 else i+1))
      else (Buffer.add_char b code.[i]; loop (i+1))
  in
  loop 0;
  let code = Buffer.contents b in
  let lex = lexical ~loc code in
  (* A backslash outside a string is legal only immediately before a physical
     newline, and that continuation must have another physical line in payload. *)
  String.iteri (fun i c ->
    if c = '\\' && (i+1 >= String.length code || code.[i+1] <> '\n'
      || i+2 = String.length code) then fail loc "unfinished logical line") lex.masked;
  let tail = String.trim lex.masked in
  if tail <> "" && tail.[String.length tail - 1] = '\\' then
    fail loc "unfinished logical line";
  code, lex

let expression ~loc code =
  let code, lex = prepare ~loc code in
  let masked = lex.masked in
  if String.trim masked = "" then fail loc "empty expression";
  let depths = delimiters ~loc masked in
  let bad = ["def"; "class"; "return"; "yield"; "break"; "continue";
             "global"; "nonlocal"; "import"; "from"; "pass"; "del";
             "raise"; "try"; "while"; "with"; "assert"] in
  if List.exists (fun w -> List.mem w bad)
       (words masked @ List.map snd lex.field_words) then
    fail loc "expected one Python expression";
  let n = String.length masked in
  let at j = if j < 0 || j >= n then ' ' else masked.[j] in
  let rec previous j =
    if j >= 0 && (List.mem (at j) [' '; '\t'; '\n'; '\r']
      || (at j = '\\' && at (j+1) = '\n')) then previous (j-1) else j in
  let rec next j =
    if j < n && List.mem (at j) [' '; '\t'; '\n'; '\r'] then next (j+1) else j in
  let token_at j =
    let rec stop k = if k < n && ident (at k) then stop (k+1) else k in
    if j < 0 || j >= n then "" else String.sub masked j (stop j-j) in
  let openers = ref [] in
  String.iteri (fun i c ->
    (match c with
    | '(' | '[' | '{' ->
        let before = at (previous (i-1)) in
        let call = c = '(' && (ident before || List.mem before [')'; ']']) in
        openers := (i, call) :: !openers
    | ')' | ']' | '}' -> openers := List.tl !openers
    | _ -> ());
    let assignment = c = '='
      && not (List.mem (at (i-1)) ['='; '!'; '<'; '>'; ':']) && at (i+1) <> '=' in
    if assignment then (
      let boundary, call = match !openers with [] -> -1, false | x::_ -> x in
      let prefix = String.sub masked (boundary+1) (i-boundary-1) in
      if not (call || List.mem "lambda" (words prefix)) then
        fail loc "expected one Python expression");
    if c = ';' || (c = ':' && depths.(i) = 0 && at (i+1) <> '='
      && not (List.mem "lambda" (words masked))) then
      fail loc "expected one Python expression";
    if c = '\n' then (
      let left = previous (i-1) and right = next (i+1) in
      let rec start j = if j >= 0 && ident (at j) then start (j-1) else j+1 in
      let left_word = token_at (start left) and right_word = token_at right in
      let continuation = ["if"; "else"; "for"; "async"; "in"; "is"; "not"; "and"; "or"; "lambda"] in
      (* String markers carry token identity separately from numeric literals.
         Adjacent single-line string tokens concatenate inside our wrapper. *)
      let left_string = List.exists (fun (a,b) -> a <= left && left < b) lex.strings in
      let right_string = List.exists (fun (a,_) -> a = right) lex.strings in
      if (ident (at left) || List.mem (at left) [')'; ']'; '}'])
        && ident (at right) && not (left_string && right_string)
        && not (List.mem left_word continuation || List.mem right_word continuation)
      then fail loc "expected one Python expression")) masked;
  "(" ^ code ^ (if String.contains code '\n' || String.contains code '#' then "\n)" else ")")

(* A logical line includes all implicit bracket and explicit backslash
   continuations. Only its first physical line establishes indentation. *)
let logical_lines masked depths =
  let lines = ref [] and start = ref 0 in
  String.iteri (fun i c ->
    if c = '\n' && depths.(i) = 0 && (i = 0 || masked.[i-1] <> '\\') then (
      lines := (!start, i) :: !lines; start := i+1)) masked;
  if !start < String.length masked then lines := (!start, String.length masked) :: !lines;
  List.rev !lines

let statements ~loc code =
  let code, lex = prepare ~loc code in
  let masked = lex.masked in
  if String.trim masked = "" then fail loc "empty statement block";
  let depths = delimiters ~loc masked in
  let lines = String.split_on_char '\n' code in
  let leading line =
    let rec loop i = if i < String.length line then
      match line.[i] with
      | ' ' -> loop (i+1)
      | '\t' | '\012' -> fail loc "tab-based indentation is not supported"
      | _ -> i
      else i in loop 0 in
  (* Tabs remain forbidden on every physical line, but continuation lines do
     not establish a suite's indentation or the block's common margin. *)
  List.iter (fun line -> ignore (leading line)) lines;
  let logical = logical_lines masked depths in
  (* Use one joined view for all logical-line checks, including decorators,
     definitions, headers and context keywords. Keep byte offsets unchanged for
     delimiter depths and replacement-field tokens; emission uses [code]. *)
  let masked = String.mapi (fun i c ->
    if (c = '\\' && i+1 < String.length masked && masked.[i+1] = '\n')
      || (c = '\n' && i > 0 && masked.[i-1] = '\\')
    then ' ' else c) masked in
  let common = List.fold_left (fun acc (start, stop) ->
    if String.trim (String.sub masked start (stop-start)) = "" then acc
    else min acc (leading (String.sub code start (stop-start)))) max_int logical in
  let levels = ref [0] and pending = ref None and contexts = ref [] in
  let decorators = ref None in
  let check_context kinds start stop =
    let text = String.sub masked start (stop-start) in
    let tokens = words text @ List.filter_map (fun (pos, word) ->
      if pos >= start && pos < stop then Some word else None) lex.field_words in
    let function_ = List.mem "function" kinds in
    let loop = List.mem "loop" kinds in
    if List.exists (fun w ->
      (List.mem w ["return"; "yield"; "global"; "nonlocal"] && not function_)
      || (List.mem w ["break"; "continue"] && not (function_ || loop))) tokens
    then fail loc "context-escaping statement"
  in
  List.iter (fun (start, stop) ->
    let text = String.sub masked start (stop-start) in
    if String.trim text <> "" then (
      let indent = leading (String.sub code start (stop-start)) - common in
      let tokens = words text in
      let decorator = (String.trim text).[0] = '@' in
      let definition = match tokens with
        | "def"::_ | "async"::"def"::_ | "class"::_ -> true
        | _ -> false in
      (* A decorator sequence must bind a definition in this payload at the
         same indentation; it must never decorate a following generated def. *)
      (match !decorators with
      | Some level when indent <> level || not (decorator || definition) ->
          fail loc "incomplete decorator sequence"
      | _ -> ());
      decorators := if decorator then Some indent else None;
      let current = List.hd !levels in
      (match !pending with
      | Some kind ->
          if indent <= current then fail loc "incomplete suite";
          levels := indent :: !levels;
          contexts := (indent, kind) :: !contexts
      | None ->
          if indent > current then fail loc "inconsistent indentation";
          while List.hd !levels > indent do levels := List.tl !levels done;
          if List.hd !levels <> indent then fail loc "inconsistent indentation");
      contexts := List.filter (fun (level, _) -> level <= indent) !contexts;
      let kinds = List.map snd !contexts in
      let tokens = words text in
      let kind, header = match tokens with
        | "def"::_ | "async"::"def"::_ -> "function", true
        | "for"::_ | "while"::_ | "async"::"for"::_ -> "loop", true
        | "if"::_ | "elif"::_ | "else"::_ | "try"::_ | "except"::_
        | "finally"::_ | "with"::_ | "class"::_ | "match"::_ | "case"::_
        | "async"::"with"::_ -> "", true
        | _ -> "", false in
      (* At header depth, := belongs to an expression, and each lambda
         consumes its own colon before the compound statement's suite colon. *)
      let rec suite_colon i lambda_depth =
        if i >= stop then None
        else if depths.(i) <> 0 then suite_colon (i+1) lambda_depth
        else if ident masked.[i] then (
          let rec word_end j =
            if j < stop && ident masked.[j] then word_end (j+1) else j in
          let j = word_end i in
          let lambda = String.sub masked i (j-i) = "lambda" in
          suite_colon j (if lambda then lambda_depth+1 else lambda_depth))
        else if masked.[i] = ':' && (i+1 >= stop || masked.[i+1] <> '=') then
          if lambda_depth = 0 then Some i else suite_colon (i+1) (lambda_depth-1)
        else suite_colon (i+1) lambda_depth
      in
      let colon = if header then suite_colon start 0 else None in
      (match colon with
      | None -> check_context kinds start stop; pending := None
      | Some colon ->
          (* Defaults, annotations and decorators execute before entering the
             suite. Only tokens after the header colon see the new context. *)
          check_context kinds start colon;
          check_context (kind :: kinds) (colon+1) stop;
          let body = String.sub masked (colon+1) (stop-colon-1) |> String.trim in
          pending := if body = "" then Some kind else None)))
    logical;
  if !pending <> None then fail loc "incomplete suite";
  if !decorators <> None then fail loc "incomplete decorator sequence";
  let rec trim = function x::xs when String.trim x = "" -> trim xs | xs -> xs in
  trim (List.rev (trim (List.rev lines)))
  |> List.map (fun line -> if String.trim line = "" then ""
      else String.sub line (min common (leading line))
        (String.length line - min common (leading line)))
