(* SPDX-License-Identifier: MIT *)
module Id_a = Id.Id (Arg)
module Id_b = Id.Id (Arg)
let () =
  assert (Id_a.cell == Id_b.cell);
  assert (Id_a.cell == Arg.cell);
  Id_a.cell := 42;
  assert (!(Id_b.cell) = 42 && !(Arg.cell) = 42);
  print_endline "identity"
