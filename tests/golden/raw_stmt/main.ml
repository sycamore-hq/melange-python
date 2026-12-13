(* SPDX-License-Identifier: MIT *)
[%%py.raw {|
  class Helpers:
      @staticmethod
      def twice(x):
          return x * 2
|}]
external twice : int -> int = "twice" [@@py.scope "Helpers"]
let () = print_endline (string_of_int (twice 21))
