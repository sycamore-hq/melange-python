(* SPDX-License-Identifier: MIT *)
exception Closed
let () =
  Printexc.register_printer (function Closed -> Some "older printer" | _ -> None);
  Printexc.register_printer (function Closed -> Some "custom failure" | _ -> None);
  Printexc.register_printer (fun _ -> failwith "printer raised");
  raise Closed
