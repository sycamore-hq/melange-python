(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
type token = Number of int | Add | Sub | Mul | Div | Mod
type result = Value of int | Error of string
let evaluate tokens =
  let rec run stack = function
    | [] -> (match stack with [n] -> Value n | _ -> Error "unused operands")
    | Number n :: rest -> run (n :: stack) rest
    | op :: rest ->
      match stack with
      | right :: left :: tail ->
        (match op with
         | Div | Mod when right = 0 -> Error "division by zero"
         | _ ->
           let n = match op with
             | Add -> left + right | Sub -> left - right
             | Mul -> left * right | Div -> left / right | Mod -> left mod right
             | Number n -> n in
           run (n :: tail) rest)
      | _ -> Error "stack underflow"
  in run [] tokens
let report label tokens =
  let answer = match evaluate (opaque tokens) with
    | Value n -> string_of_int n | Error reason -> "error: " ^ reason in
  print_endline (label ^ " = " ^ answer)
let () =
  report "(8+3)*2" [Number 8; Number 3; Add; Number 2; Mul];
  report "20-6/2" [Number 20; Number 6; Number 2; Div; Sub];
  report "17 mod 5" [Number 17; Number 5; Mod];
  report "-17/5" [Number (-17); Number 5; Div];
  report "-17 mod 5" [Number (-17); Number 5; Mod];
  report "divide zero" [Number 9; Number 0; Div];
  report "mod zero" [Number 9; Number 0; Mod];
  report "missing operand" [Number 1; Add];
  report "leftovers" [Number 1; Number 2];
  report "empty" []
