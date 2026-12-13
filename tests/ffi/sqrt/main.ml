(* SPDX-License-Identifier: MIT *)
external sqrt : float -> float = "sqrt" [@@py.module "math"]
external pi : float = "pi" [@@py.module "math"]
let () =
  print_float (sqrt 81.); print_newline ();
  print_endline (if pi > 3. && pi < 4. then "pi is between 3 and 4" else "unexpected pi")
