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

let is_keyword = function
  | "False" | "None" | "True" | "and" | "as" | "assert" | "async" | "await"
  | "break" | "case" | "class" | "continue" | "def" | "del" | "elif" | "else"
  | "except" | "finally" | "for" | "from" | "global" | "if" | "import" | "in"
  | "is" | "lambda" | "match" | "nonlocal" | "not" | "or" | "pass" | "raise"
  | "_" | "return" | "try" | "type" | "while" | "with" | "yield" ->
      true
  | _ -> false

let is_hard_keyword name =
  is_keyword name && not (List.mem name [ "match"; "case"; "type"; "_" ])

(* Python forbids binding __debug__ even though it is not a keyword.
   Attribute access with this spelling remains legal. *)
let is_binding_reserved name = is_keyword name || name = "__debug__"
