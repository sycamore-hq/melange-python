(* SPDX-License-Identifier: MIT *)
module type S = sig val x : int val y : int end
module type Out = sig
  val total : int
  val next : unit -> int
  module Sub : sig val value : int end
end
module Make (X : S) : Out = struct
  let private_helper n = n + X.y
  let total = private_helper X.x
  let counter = ref 0
  let next () = incr counter; !counter
  module Sub = struct let value = total + 1 end
end
module Pair (A : S) (B : S) = struct
  let value = A.x + B.y
end
module Gen () = struct
  let counter = ref 0
  let next () = incr counter; !counter
end
module type Names = sig
  val def : int val def_ : int val x_prime : int val x' : int
  val __dict__ : int val __class__ : int val source__dict__ : int
end
module Names (X : Names) = struct
  let def = X.def
  let def_ = X.def_
  let x' = X.x'
  let x_prime = X.x_prime
  let __dict__ = X.__dict__
  let __class__ = X.__class__
  let source__dict__ = X.source__dict__
end
(* An exact parameter signature passes the Python compilation-unit module
   directly, without a signature-coercion namespace. *)
module Exact (X : module type of External_arg) = struct
  let total = X.x + X.y
  let __dict__ = X.__dict__
  let x_prime = X.x_prime
end

module Consume (X : Out) = struct
  let value = X.total + X.Sub.value
end
