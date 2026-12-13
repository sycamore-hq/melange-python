(* SPDX-License-Identifier: MIT *)
external opaque : 'a -> 'a = "%opaque"
let () =
  print_endline (if (opaque (-1) land opaque 255) = (255) then "ok 0" else "FAIL 0");
  print_endline (if (opaque 128 lor opaque 1) = (129) then "ok 1" else "FAIL 1");
  print_endline (if (opaque (-1) lxor opaque 255) = (-256) then "ok 2" else "FAIL 2");
  print_endline (if (opaque (-1) lsr opaque 1) = (2147483647) then "ok 3" else "FAIL 3");
  print_endline (if (opaque (-1) lsr opaque 0) = (-1) then "ok 4" else "FAIL 4");
  print_endline (if (opaque (-1) asr opaque 1) = (-1) then "ok 5" else "FAIL 5");
  print_endline (if (opaque 1 lsl opaque 31) = (-2147483648) then "ok 6" else "FAIL 6");
  print_endline (if (opaque 1 lsl opaque 32) = (1) then "ok 7" else "FAIL 7");
  print_endline (if (opaque 8 lsr opaque 33) = (4) then "ok 8" else "FAIL 8");
  print_endline (if (opaque (-8) asr opaque 33) = (-4) then "ok 9" else "FAIL 9");
  print_endline (if (opaque 1 lsl opaque (-1)) = (-2147483648) then "ok 10" else "FAIL 10");
  print_endline "done"
