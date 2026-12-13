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

(* Python IR. Existing name assignment and If callers remain source compatible.
   An If in a singleton else block prints as elif. [] omits the else;
   [Pass] requests an explicit empty else. Optional try blocks use Some []. *)

type unary_op = Not | Neg | Pos | BitNot

type binary_op =
  | Add
  | Sub
  | Mul
  | Div
  | FloorDiv
  | Mod
  | Pow
  | BitAnd
  | BitOr
  | BitXor
  | LShift
  | RShift

type boolean_op = And | Or

type comparison_op =
  | Eq
  | NotEq
  | Lt
  | LtE
  | Gt
  | GtE
  | Is
  | IsNot
  | In
  | NotIn

type expr =
  | RawExpr of string
  | Unit
  | Bool of bool
  | Int of int
  | Num of string
  | Str of string
  | Name of string
  | Call of expr * expr list
  | Runtime of string * expr list
  | Attr of expr * string
  | Subscript of expr * expr
  | Unary of unary_op * expr
  | Binary of binary_op * expr * expr
  | Boolean of boolean_op * expr * expr
  | Compare of comparison_op * expr * expr
  | IfExp of { test : expr; body : expr; orelse : expr }
  | Tuple of expr list
  | List of expr list
  | Dict of (expr * expr) list
  | Lambda of { params : string list; body : expr }

type target =
  | TargetName of string
  | TargetTuple of target list
  | TargetAttr of expr * string
  | TargetSubscript of expr * expr

(* AugAssign accepts a single target; tuple unpacking is only valid in Set. *)
type stmt =
  | RawStmt of string list
  | Assign of string * expr
  | Set of target * expr
  | AugAssign of target * binary_op * expr
  | Expr of expr
  | Return of expr
  | Function of { name : string; params : string list; body : stmt list }
  | If of expr * stmt list * stmt list
  | While of { test : expr; body : stmt list }
  | For of { target : string; iter : expr; body : stmt list }
  | Pass
  | Break
  | Continue
  | Try of {
      body : stmt list;
      handlers : handler list;
      orelse : stmt list option;
      finalbody : stmt list option;
    }
  | Raise of { exc : expr option; cause : expr option }
  | Import of (string * string option) list
  | ImportFrom of { module_ : string; names : (string * string option) list }
  | Global of string list
  | Nonlocal of string list

and handler = { type_ : expr option; name : string option; body : stmt list }

type program = stmt list
