(* SPDX-License-Identifier: MIT *)
module Apply (B : sig val add : int -> int -> int end) = struct
  let answer () = B.add 20 22
end
module Applied = Apply (Bar)

let answer () =
  let direct = Bar.add 20 22 in
  assert (direct = Applied.answer ());
  direct
