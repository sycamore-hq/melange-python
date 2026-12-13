(* Copyright (c) 2022 Gabriel Scherer

This implementation is provided under the MIT license -- see ../LICENSE. *)

(* Python supports one domain. Callbacks before a first spawn never run. *)
type 'a t = { id : int }
let spawn _ = failwith "Domain.spawn: unsupported on Python"
let join _ = failwith "Domain.join: unsupported on Python"
let get_id t = t.id
type id = int
let self () = 0
let self_index () = 0
let is_main_domain () = true
let recommended_domain_count () = 1
let cpu_relax () = ()
let before_first_spawn _ = ()
let at_exit = Stdlib.at_exit
module DLS = struct
  type 'a key = { mutable value : 'a option; init : unit -> 'a }
  let new_key ?split_from_parent:_ init = { value = None; init }
  let get key = match key.value with
    | Some value -> value
    | None ->
        let value = key.init () in
        (* Re-entrant initialization may already have populated this key. *)
        match key.value with
        | Some stored -> stored
        | None -> key.value <- Some value; value
  let set key value = key.value <- Some value
end
