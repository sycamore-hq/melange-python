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

(* Print Py IR as Python 3.12 source. Strings contain UTF-8 bytes;
   surrogateescape preserves invalid bytes across the Python text boundary. *)
let quote s =
  let text =
    let b = Buffer.create (String.length s) in
    let byte i = Char.code s.[i] in
    let rec loop i =
      if i < String.length s then
        let c = byte i in
        let n =
          if c < 128 then 1
          else if c >= 194 && c <= 223 then 2
          else if c <= 239 && c >= 224 then 3
          else if c >= 240 && c <= 244 then 4
          else 0
        in
        let valid =
          n > 0
          && i + n <= String.length s
          && (let rec cont j =
                j = n
                || (byte (i + j) >= 128 && byte (i + j) <= 191 && cont (j + 1))
              in
              cont 1)
          && (n < 3
             || (c <> 224 || byte (i + 1) >= 160)
                && (c <> 237 || byte (i + 1) < 160))
          && (n < 4
             || (c <> 240 || byte (i + 1) >= 144)
                && (c <> 244 || byte (i + 1) < 144))
        in
        if valid then (
          let cp =
            ref
              (c
              land
              if n = 1 then 127
              else if n = 2 then 31
              else if n = 3 then 15
              else 7)
          in
          for j = 1 to n - 1 do
            cp := (!cp lsl 6) lor (byte (i + j) land 63)
          done;
          (match !cp with
          | 34 -> Buffer.add_string b "\\\""
          | 92 -> Buffer.add_string b "\\\\"
          | 10 -> Buffer.add_string b "\\n"
          | 13 -> Buffer.add_string b "\\r"
          | 9 -> Buffer.add_string b "\\t"
          | x when x < 32 || (x >= 127 && x <= 255) ->
              Printf.bprintf b "\\x%02x" x
          | x when x >= 256 -> Printf.bprintf b "\\U%08x" x
          | x -> Buffer.add_char b (Char.chr x));
          loop (i + n))
        else (
          Printf.bprintf b "\\udc%02x" c;
          loop (i + 1))
    in
    loop 0;
    Buffer.contents b
  in
  "\"" ^ text ^ "\""

let binary = function
  | Py.Add -> ("+", 90)
  | Py.Sub -> ("-", 90)
  | Py.Mul -> ("*", 100)
  | Py.Div -> ("/", 100)
  | Py.FloorDiv -> ("//", 100)
  | Py.Mod -> ("%", 100)
  | Py.Pow -> ("**", 120)
  | Py.BitAnd -> ("&", 70)
  | Py.BitXor -> ("^", 60)
  | Py.BitOr -> ("|", 50)
  | Py.LShift -> ("<<", 80)
  | Py.RShift -> (">>", 80)

let comparison = function
  | Py.Eq -> "=="
  | Py.NotEq -> "!="
  | Py.Lt -> "<"
  | Py.LtE -> "<="
  | Py.Gt -> ">"
  | Py.GtE -> ">="
  | Py.Is -> "is"
  | Py.IsNot -> "is not"
  | Py.In -> "in"
  | Py.NotIn -> "not in"

let precedence = function
  | Py.Lambda _ -> 0
  | Py.IfExp _ -> 10
  | Py.Boolean (Py.Or, _, _) -> 20
  | Py.Boolean (Py.And, _, _) -> 30
  | Py.Unary (Py.Not, _) -> 35
  | Py.Compare _ -> 40
  | Py.Binary (op, _, _) -> snd (binary op)
  | Py.Unary _ -> 110
  | Py.Int n when n < 0 -> 110
  | Py.Num s when String.length s > 0 && (s.[0] = '-' || s.[0] = '+') -> 110
  | _ -> 130

let rec expr e = context (-1) e

and context min e =
  let result =
    match e with
    | Py.RawExpr code -> code
    | Py.Unit -> "None"
    | Py.Bool true -> "True"
    | Py.Bool false -> "False"
    | Py.Int n -> string_of_int n
    | Py.Num n -> n
    | Py.Str s -> quote s
    | Py.Name n -> n
    | Py.Call (fn, args) -> call (context 130 fn) args
    | Py.Runtime (fn, args) -> call fn args
    | Py.Attr (obj, name) -> attribute obj name
    | Py.Subscript (obj, index) -> context 130 obj ^ "[" ^ expr index ^ "]"
    | Py.Unary (op, x) ->
        (match op with
          | Py.Not -> "not "
          | Py.Neg -> "-"
          | Py.Pos -> "+"
          | Py.BitNot -> "~")
        ^ context (precedence e) x
    | Py.Binary (op, a, b) ->
        let token, p = binary op in
        (* Python power associates right; all other binary operators left.
         Keep equal-precedence right children grouped even for + and *. *)
        context (if op = Py.Pow then p + 1 else p) a
        ^ " " ^ token ^ " "
        ^ context (if op = Py.Pow then p else p + 1) b
    | Py.Boolean (op, a, b) ->
        let p = precedence e in
        context p a
        ^ (if op = Py.And then " and " else " or ")
        ^ context (p + 1) b
    | Py.Compare (op, a, b) ->
        context 41 a ^ " " ^ comparison op ^ " " ^ context 41 b
    | Py.IfExp { test; body; orelse } ->
        context 11 body ^ " if " ^ context 11 test ^ " else "
        ^ context 11 orelse
    | Py.Tuple xs -> tuple (List.map expr xs)
    | Py.List xs -> "[" ^ String.concat ", " (List.map expr xs) ^ "]"
    | Py.Dict xs ->
        "{"
        ^ String.concat ", "
            (List.map (fun (k, v) -> context 1 k ^ ": " ^ expr v) xs)
        ^ "}"
    | Py.Lambda { params; body } ->
        "lambda"
        ^ (if params = [] then "" else " " ^ String.concat ", " params)
        ^ ": " ^ expr body
  in
  if precedence e < min then "(" ^ result ^ ")" else result

and tuple = function
  | [ x ] -> "(" ^ x ^ ",)"
  | xs -> "(" ^ String.concat ", " xs ^ ")"

and attribute obj name =
  let base =
    match obj with
    | Py.Int _ | Py.Num _ -> "(" ^ expr obj ^ ")"
    | _ -> context 130 obj
  in
  base ^ "." ^ name

and call fn args = fn ^ "(" ^ String.concat ", " (List.map expr args) ^ ")"

let rec target = function
  | Py.TargetName n -> n
  | Py.TargetTuple xs -> tuple (List.map target xs)
  | Py.TargetAttr (obj, name) -> attribute obj name
  | Py.TargetSubscript (obj, index) -> context 130 obj ^ "[" ^ expr index ^ "]"

let rec expr_uses name = function
  | Py.Runtime (fn, args) ->
      fn = name
      || (String.length fn > String.length name
         && String.sub fn 0 (String.length name + 1) = name ^ ".")
      || List.exists (expr_uses name) args
  | Py.Call (fn, args) -> expr_uses name fn || List.exists (expr_uses name) args
  | Py.Attr (x, _) | Py.Unary (_, x) | Py.Lambda { body = x; _ } ->
      expr_uses name x
  | Py.Subscript (a, b)
  | Py.Binary (_, a, b)
  | Py.Boolean (_, a, b)
  | Py.Compare (_, a, b) ->
      expr_uses name a || expr_uses name b
  | Py.IfExp { test; body; orelse } ->
      List.exists (expr_uses name) [ test; body; orelse ]
  | Py.Tuple xs | Py.List xs -> List.exists (expr_uses name) xs
  | Py.Dict xs ->
      List.exists (fun (a, b) -> expr_uses name a || expr_uses name b) xs
  | Py.RawExpr _ | Py.Unit | Py.Bool _ | Py.Int _ | Py.Num _ | Py.Str _ | Py.Name _ -> false

let rec target_uses name = function
  | Py.TargetName _ -> false
  | Py.TargetTuple xs -> List.exists (target_uses name) xs
  | Py.TargetAttr (x, _) -> expr_uses name x
  | Py.TargetSubscript (a, b) -> expr_uses name a || expr_uses name b

let rec uses_runtime name stmts = List.exists (stmt_uses name) stmts

and stmt_uses name = function
  | Py.Assign (_, e) | Py.Expr e | Py.Return e -> expr_uses name e
  | Py.Set (t, e) | Py.AugAssign (t, _, e) ->
      target_uses name t || expr_uses name e
  | Py.Function { body; _ } -> uses_runtime name body
  | Py.For { iter; body; _ } -> expr_uses name iter || uses_runtime name body
  | Py.While { test; body } -> expr_uses name test || uses_runtime name body
  | Py.If (c, t, e) ->
      expr_uses name c || uses_runtime name t || uses_runtime name e
  | Py.Try { body; handlers; orelse; finalbody } ->
      uses_runtime name body
      || List.exists
           (fun (h : Py.handler) ->
             Option.fold ~none:false ~some:(expr_uses name) h.type_
             || uses_runtime name h.body)
           handlers
      || List.exists
           (Option.fold ~none:false ~some:(uses_runtime name))
           [ orelse; finalbody ]
  | Py.Raise { exc; cause } ->
      List.exists
        (Option.fold ~none:false ~some:(expr_uses name))
        [ exc; cause ]
  | Py.RawStmt _ | Py.Pass | Py.Break | Py.Continue | Py.Import _ | Py.ImportFrom _
  | Py.Global _ | Py.Nonlocal _ ->
      false

let add_line buf indent line =
  Buffer.add_string buf (String.make (indent * 4) ' ' ^ line ^ "\n")

let aliases xs =
  String.concat ", "
    (List.map
       (fun (name, alias) ->
         name ^ Option.fold ~none:"" ~some:(fun n -> " as " ^ n) alias)
       xs)

let rec dump_stmt buf indent = function
  | Py.RawStmt lines -> List.iter (add_line buf indent) lines
  | Py.Assign (name, value) -> add_line buf indent (name ^ " = " ^ expr value)
  | Py.Set (t, e) -> add_line buf indent (target t ^ " = " ^ expr e)
  | Py.AugAssign (t, op, e) ->
      (match t with
      | Py.TargetTuple _ -> invalid_arg "tuple augmented assignment"
      | _ -> ());
      add_line buf indent (target t ^ " " ^ fst (binary op) ^ "= " ^ expr e)
  | Py.Expr e -> add_line buf indent (expr e)
  | Py.Return e -> add_line buf indent ("return " ^ expr e)
  | Py.Pass -> add_line buf indent "pass"
  | Py.Break -> add_line buf indent "break"
  | Py.Continue -> add_line buf indent "continue"
  | Py.Function { name; params; body } ->
      add_line buf indent
        ("def " ^ name ^ "(" ^ String.concat ", " params ^ "):");
      dump_block buf (indent + 1) body
  | Py.If (c, t, e) -> dump_if buf indent "if" c t e
  | Py.For { target; iter; body } ->
      add_line buf indent ("for " ^ target ^ " in " ^ expr iter ^ ":");
      dump_block buf (indent + 1) body
  | Py.While { test; body } ->
      add_line buf indent ("while " ^ expr test ^ ":");
      dump_block buf (indent + 1) body
  | Py.Try { body; handlers; orelse; finalbody } ->
      if handlers = [] && finalbody = None then
        invalid_arg "try needs except or finally";
      if handlers = [] && orelse <> None then
        invalid_arg "try else needs except";
      add_line buf indent "try:";
      dump_block buf (indent + 1) body;
      List.iter
        (fun (h : Py.handler) ->
          if h.type_ = None && h.name <> None then
            invalid_arg "bare except cannot bind a name";
          add_line buf indent
            ("except"
            ^ Option.fold ~none:"" ~some:(fun e -> " " ^ context 1 e) h.type_
            ^ Option.fold ~none:"" ~some:(fun n -> " as " ^ n) h.name
            ^ ":");
          dump_block buf (indent + 1) h.body)
        handlers;
      optional_block buf indent "else" orelse;
      optional_block buf indent "finally" finalbody
  | Py.Raise { exc; cause } ->
      if exc = None && cause <> None then
        invalid_arg "raise from needs an exception";
      add_line buf indent
        ("raise"
        ^ Option.fold ~none:"" ~some:(fun e -> " " ^ expr e) exc
        ^ Option.fold ~none:"" ~some:(fun e -> " from " ^ expr e) cause)
  | Py.Import xs -> add_line buf indent ("import " ^ aliases xs)
  | Py.ImportFrom { module_; names } ->
      add_line buf indent ("from " ^ module_ ^ " import " ^ aliases names)
  | Py.Global xs -> add_line buf indent ("global " ^ String.concat ", " xs)
  | Py.Nonlocal xs -> add_line buf indent ("nonlocal " ^ String.concat ", " xs)

and dump_if buf indent keyword cond then_ else_ =
  add_line buf indent (keyword ^ " " ^ expr cond ^ ":");
  dump_block buf (indent + 1) then_;
  match else_ with
  | [] -> ()
  | [ Py.If (c, t, e) ] -> dump_if buf indent "elif" c t e
  | xs ->
      add_line buf indent "else:";
      dump_block buf (indent + 1) xs

and optional_block buf indent keyword = function
  | None -> ()
  | Some body ->
      add_line buf indent (keyword ^ ":");
      dump_block buf (indent + 1) body

and dump_block buf indent = function
  | [] -> add_line buf indent "pass"
  | stmts -> List.iter (dump_stmt buf indent) stmts

let render (program : Py.program) =
  let buf = Buffer.create 256 in
  Buffer.add_string buf "# Generated by Melange (Python target). Do not edit.\n";
  let futures, program = List.partition (function
    | Py.ImportFrom {module_ = "__future__"; _} -> true | _ -> false) program in
  List.iter (dump_stmt buf 0) futures;
  if uses_runtime "print_endline" program then
    Buffer.add_string buf "from melange_runtime.stdio import print_endline\n\n";
  if uses_runtime "caml_exceptions" program then
    Buffer.add_string buf "from melange_runtime import caml_exceptions\n\n";
  if uses_runtime "caml_int32" program then
    Buffer.add_string buf "from melange_runtime import caml_int32\n\n";
  if uses_runtime "caml_option" program then
    Buffer.add_string buf "from melange_runtime import caml_option\n\n";
  if uses_runtime "caml_block" program then
    Buffer.add_string buf "from melange_runtime import caml_block\n\n";
  if uses_runtime "caml_ref" program then
    Buffer.add_string buf "from melange_runtime import caml_ref\n\n";
  if uses_runtime "caml_phys" program then
    Buffer.add_string buf "from melange_runtime import caml_phys\n\n";
  if uses_runtime "caml_polyvar" program then
    Buffer.add_string buf "from melange_runtime import caml_polyvar\n\n";
  List.iter (fun name ->
    if uses_runtime name program then
      Buffer.add_string buf ("from melange_runtime import " ^ name ^ "\n\n"))
    ["caml_io"; "caml_sys"; "caml_array"; "caml_int64"; "caml_compare"; "caml_hash"; "caml_ffi"; "caml_module"; "caml_float"; "caml_string"; "caml_bytes"; "caml_format"];
  if uses_runtime "curry" program then
    Buffer.add_string buf "from melange_runtime import curry\n\n";
  dump_block buf 0 program;
  Buffer.contents buf

let write path program =
  let oc = open_out path in
  Fun.protect
    ~finally:(fun () -> close_out oc)
    (fun () -> output_string oc (render program))
