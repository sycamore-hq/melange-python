(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let () =
  print_endline (if (opaque 2147483647 + opaque 1) = (-2147483648) then "ok 0" else "FAIL 0");
  print_endline (if (opaque (-2147483648) - opaque 1) = (2147483647) then "ok 1" else "FAIL 1");
  print_endline (if (- (opaque (-2147483648))) = (-2147483648) then "ok 2" else "FAIL 2");
  print_endline (if (opaque 2147483647 + 1) = (-2147483648) then "ok 3" else "FAIL 3");
  print_endline (if (opaque 65536 * opaque 65536) = (0) then "ok 4" else "FAIL 4");
  print_endline (if (opaque (-3) + opaque 2) = (-1) then "ok 5" else "FAIL 5");
  print_endline "done"
