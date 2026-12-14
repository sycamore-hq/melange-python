(* SPDX-License-Identifier: MIT *)
exception Closed
let () =
  Printexc.register_printer (fun _ -> failwith "printer raised");
  raise Closed
