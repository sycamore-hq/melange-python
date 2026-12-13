(* SPDX-License-Identifier: MIT *)
(* Coordinator-approved NAT-770 boundary: upstream Lam passes normalize these
   source partial/over-applications to full-arity functions and calls. Surviving
   non-full/unknown Lam applications are tested separately and require NAT-771. *)
let f x y = print_endline "partial body"; x + y
let g = f 2
let return_function x = fun y -> print_endline "returned body"; x + y
let () =
  if g 3 = 5 then print_endline "normalized partial";
  if return_function 2 3 = 5 then print_endline "normalized over-application"
