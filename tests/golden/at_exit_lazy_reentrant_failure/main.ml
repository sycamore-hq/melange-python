(* SPDX-License-Identifier: MIT *)
let () = let x : unit Lazy.t = lazy (exit 7) in at_exit (fun () -> failwith "boom"); at_exit (fun () -> Lazy.force x); (try exit 0 with Failure _ -> ()); Lazy.force x
