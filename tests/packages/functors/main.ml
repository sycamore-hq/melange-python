(* SPDX-License-Identifier: MIT *)
let show n = print_int n; print_newline ()
let () =
  show Lib.Inst.total;
  show (Lib.Inst.next ());
  show (Lib.Inst.next ());
  show (Lib.Again.next ());
  show Lib.Full.value;
  show Lib.Applied.value;
  show Lib.From_sub.total;
  show Lib.From_result.total;
  show Lib.Inst.Sub.value;
  show (Lib.G1.next ());
  show (Lib.G1.next ());
  show (Lib.G2.next ());
  show Lib.Named.def;
  show Lib.Named.def_;
  show Lib.Named.x';
  show Lib.Named.x_prime;
  show Lib.Named.__dict__;
  show Lib.Named.__class__;
  show Lib.Named.source__dict__;
  show Lib.Named_again.__dict__;
  show Lib.Named_again.x_prime;
  show Lib.Included.total
let () =
  show Lib.Direct.total;
  show Lib.Direct.__dict__;
  show Lib.Direct.x_prime;
  show Lib.Local_result.value;
  show Lib.Result_result.value
