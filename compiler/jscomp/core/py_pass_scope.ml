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

(* Rename identifiers that clash with Python keywords. *)

let is_keyword = function
  | "False" | "None" | "True" | "and" | "as" | "assert" | "async" | "await"
  | "break" | "case" | "class" | "continue" | "def" | "del" | "elif" | "else"
  | "except" | "finally" | "for" | "from" | "global" | "if" | "import" | "in"
  | "is" | "lambda" | "match" | "nonlocal" | "not" | "or" | "pass" | "raise"
  | "return" | "try" | "type" | "while" | "with" | "yield" ->
      true
  | _ -> false

let rename name = if is_keyword name then name ^ "_" else name

let rec map_expr = function
  | Py.Name name -> Py.Name (rename name)
  | Py.Call (fn, args) -> Py.Call (map_expr fn, List.map map_expr args)
  | Py.Runtime (fn, args) -> Py.Runtime (fn, List.map map_expr args)
  | Py.Attr (x, n) -> Py.Attr (map_expr x, n)
  | Py.Subscript (a, b) -> Py.Subscript (map_expr a, map_expr b)
  | Py.Unary (op, x) -> Py.Unary (op, map_expr x)
  | Py.Binary (op, a, b) -> Py.Binary (op, map_expr a, map_expr b)
  | Py.Boolean (op, a, b) -> Py.Boolean (op, map_expr a, map_expr b)
  | Py.Compare (op, a, b) -> Py.Compare (op, map_expr a, map_expr b)
  | Py.IfExp { test; body; orelse } ->
      Py.IfExp
        { test = map_expr test; body = map_expr body; orelse = map_expr orelse }
  | Py.Tuple xs -> Py.Tuple (List.map map_expr xs)
  | Py.List xs -> Py.List (List.map map_expr xs)
  | Py.Dict xs -> Py.Dict (List.map (fun (a, b) -> (map_expr a, map_expr b)) xs)
  | Py.Lambda { params; body } ->
      Py.Lambda { params = List.map rename params; body = map_expr body }
  | (Py.Unit | Py.Bool _ | Py.Int _ | Py.Num _ | Py.Str _) as expr -> expr

let rec map_target = function
  | Py.TargetName n -> Py.TargetName (rename n)
  | Py.TargetTuple xs -> Py.TargetTuple (List.map map_target xs)
  | Py.TargetAttr (x, n) -> Py.TargetAttr (map_expr x, n)
  | Py.TargetSubscript (a, b) -> Py.TargetSubscript (map_expr a, map_expr b)

(* Imported external names and attributes stay unchanged; only local bindings
   are renamed. Add an alias if an unaliased import binds a Python keyword. *)
let map_alias (n, a) =
  ( n,
    match a with
    | Some x -> Some (rename x)
    | None when is_keyword n -> Some (rename n)
    | None -> None )

let rec map_stmt = function
  | Py.Assign (name, expr) -> Py.Assign (rename name, map_expr expr)
  | Py.Set (t, e) -> Py.Set (map_target t, map_expr e)
  | Py.AugAssign (t, op, e) -> Py.AugAssign (map_target t, op, map_expr e)
  | Py.Expr expr -> Py.Expr (map_expr expr)
  | Py.Return expr -> Py.Return (map_expr expr)
  | Py.Function { name; params; body } ->
      Py.Function
        {
          name = rename name;
          params = List.map rename params;
          body = map_block body;
        }
  | Py.If (cond, then_, else_) ->
      Py.If (map_expr cond, map_block then_, map_block else_)
  | Py.While { test; body } ->
      Py.While { test = map_expr test; body = map_block body }
  | Py.Try { body; handlers; orelse; finalbody } ->
      Py.Try
        {
          body = map_block body;
          handlers =
            List.map
              (fun (h : Py.handler) ->
                {
                  Py.type_ = Option.map map_expr h.type_;
                  name = Option.map rename h.name;
                  body = map_block h.body;
                })
              handlers;
          orelse = Option.map map_block orelse;
          finalbody = Option.map map_block finalbody;
        }
  | Py.Raise { exc; cause } ->
      Py.Raise
        { exc = Option.map map_expr exc; cause = Option.map map_expr cause }
  | Py.Import xs -> Py.Import (List.map map_alias xs)
  | Py.ImportFrom { module_; names } ->
      Py.ImportFrom { module_; names = List.map map_alias names }
  | Py.Global xs -> Py.Global (List.map rename xs)
  | Py.Nonlocal xs -> Py.Nonlocal (List.map rename xs)
  | (Py.Pass | Py.Break | Py.Continue) as stmt -> stmt

and map_block stmts =
  List.concat_map
    (function
      | Py.Import xs
        when List.exists
               (fun (path, alias) ->
                 let root = List.hd (String.split_on_char '.' path) in
                 alias = None && root <> path && is_keyword root)
               xs ->
          (* Importing pkg.sub binds pkg. An alias on pkg.sub would instead
           bind the submodule. Load the path, then alias the root package.
           Keep order for mixed import lists and leave external paths intact. *)
          List.concat_map
            (fun ((path, alias) as item) ->
              let root = List.hd (String.split_on_char '.' path) in
              if alias = None && root <> path && is_keyword root then
                [ Py.Import [ item ]; Py.Import [ (root, Some (rename root)) ] ]
              else [ Py.Import [ map_alias item ] ])
            xs
      | stmt -> [ map_stmt stmt ])
    stmts

let apply program = map_block program
