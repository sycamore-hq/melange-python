(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let () =
  print_endline (if (opaque (-7) / opaque 2) = (-3) then "ok 0" else "FAIL 0");
  print_endline (if (opaque 7 / opaque (-2)) = (-3) then "ok 1" else "FAIL 1");
  print_endline (if (opaque (-7) / opaque (-2)) = (3) then "ok 2" else "FAIL 2");
  print_endline (if (opaque (-7) mod opaque 2) = (-1) then "ok 3" else "FAIL 3");
  print_endline (if (opaque 7 mod opaque (-2)) = (1) then "ok 4" else "FAIL 4");
  print_endline (if (opaque (-7) mod opaque (-2)) = (-1) then "ok 5" else "FAIL 5");
  print_endline (if (opaque (-2147483648) / opaque (-1)) = (-2147483648) then "ok 6" else "FAIL 6");
  print_endline (if (opaque (-2147483648) mod opaque (-1)) = (0) then "ok 7" else "FAIL 7");
  print_endline "done"
