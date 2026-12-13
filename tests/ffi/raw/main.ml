(* SPDX-License-Identifier: MIT *)
[%%py.raw {|
  class Helpers:
      @staticmethod
      def twice(x):
          return x * 2
|}]
external twice : int -> int = "twice" [@@py.scope "Helpers"]
let offset : int = [%py.raw "1 + 1"]
let () = print_int (twice 20 + offset); print_newline ()
