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
let ident = function 'a'..'z' | 'A'..'Z' | '_' | '0'..'9' -> true | _ -> false

(* Mask tokens only for structural checks. Emission always uses the original
   bytes. Replacement fields recurse into the lexer (PEP 701), including format
   specifications and nested literals with the same quote as the outer token. *)
let lexical ~loc code =
  let n = String.length code in
  let masked = Bytes.of_string code in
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
          else field j stack
      | '(' | '[' | '{' as c -> field (i+1) (c::stack)
      | '}' when stack = [] -> i+1
      | ')' | ']' | '}' ->
          (match stack with _::rest -> field (i+1) rest
           | [] -> fail loc "incompatible replacement-field delimiters")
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
  Bytes.to_string masked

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

let expression ~loc code =
  let masked = lexical ~loc code in
  if String.trim masked = "" then fail loc "empty expression";
  let depths = delimiters ~loc masked in
  let bad = ["def"; "class"; "return"; "yield"; "break"; "continue";
             "global"; "nonlocal"; "import"; "from"; "pass"; "del";
             "raise"; "try"; "while"; "with"; "assert"] in
  if List.exists (fun w -> List.mem w bad) (words masked) then
    fail loc "expected one Python expression";
  let n = String.length masked in
  let at j = if j < 0 || j >= n then ' ' else masked.[j] in
  let rec previous j =
    if j >= 0 && List.mem (at j) [' '; '\t'; '\n'; '\r'] then previous (j-1) else j in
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
      (* Equals is expression syntax only in keyword arguments and lambda
         defaults. A grouping parenthesis cannot hide a statement assignment. *)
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
      if (ident (at left) || List.mem (at left) [')'; ']'; '}'])
        && ident (at right)
        && not (List.mem left_word continuation || List.mem right_word continuation)
      then fail loc "expected one Python expression")) masked;
  (* A final newline prevents a trailing comment from consuming our delimiter. *)
  "(" ^ code ^ (if String.contains code '\n' || String.contains code '#' then "\n)" else ")")

let statements ~loc code =
  let masked = lexical ~loc code in
  if String.trim masked = "" then fail loc "empty statement block";
  let depths = delimiters ~loc masked in
  let lines = String.split_on_char '\n' code in
  let masks = String.split_on_char '\n' masked in
  let leading line =
    let rec loop i = if i < String.length line then
      match line.[i] with
      | ' ' -> loop (i+1)
      | '\t' | '\012' -> fail loc "tab-based indentation is not supported"
      | _ -> i
      else i in loop 0 in
  let common = List.fold_left (fun acc line ->
    if String.trim line = "" then acc else min acc (leading line)) max_int lines in
  let levels = ref [0] and pending = ref false and offset = ref 0 in
  let contexts = ref [] and next_context = ref "" in
  List.iter2 (fun line mask ->
    let indent = leading line - common in
    let text = String.trim mask in
    let continuation = !offset < Array.length depths && depths.(!offset) > 0 in
    if text <> "" && not continuation then (
      let current = List.hd !levels in
      if !pending then (
        if indent <= current then fail loc "incomplete suite";
        levels := indent :: !levels;
        contexts := (indent, !next_context) :: !contexts)
      else if indent > current then fail loc "inconsistent indentation"
      else (
        while List.hd !levels > indent do levels := List.tl !levels done;
        if List.hd !levels <> indent then fail loc "inconsistent indentation");
      contexts := List.filter (fun (level, _) -> level <= indent) !contexts;
      let tokens = words text in
      let kind = match tokens with
        | "def"::_ | "async"::"def"::_ -> "function"
        | "for"::_ | "while"::_ | "async"::"for"::_ -> "loop"
        | _ -> "" in
      let inside kind = List.exists (fun (_, k) -> k = kind) !contexts in
      let function_ = inside "function" || kind = "function" in
      let loop = inside "loop" || kind = "loop" in
      if List.exists (fun w ->
        (List.mem w ["return"; "yield"; "global"; "nonlocal"] && not function_)
        || (List.mem w ["break"; "continue"] && not (function_ || loop))) tokens
      then fail loc "context-escaping statement";
      next_context := kind;
      pending := text.[String.length text - 1] = ':');
    if continuation then (
      let function_ = List.exists (fun (_, k) -> k = "function") !contexts in
      let loop = List.exists (fun (_, k) -> k = "loop") !contexts in
      if List.exists (fun w ->
        (List.mem w ["return"; "yield"; "global"; "nonlocal"] && not function_)
        || (List.mem w ["break"; "continue"] && not (function_ || loop))) (words text)
      then fail loc "context-escaping statement");
    offset := !offset + String.length line + 1) lines masks;
  if !pending then fail loc "incomplete suite";
  let rec trim = function x::xs when String.trim x = "" -> trim xs | xs -> xs in
  trim (List.rev (trim (List.rev lines)))
  |> List.map (fun line -> if String.trim line = "" then ""
      else String.sub line common (String.length line - common))
