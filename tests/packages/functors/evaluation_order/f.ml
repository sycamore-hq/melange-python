(* SPDX-License-Identifier: MIT *)
module type S = sig val x : int end
module F (A : S) (B : S) = struct
  let x = print_int 3; A.x + B.x
end
