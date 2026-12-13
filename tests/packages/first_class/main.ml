(* SPDX-License-Identifier: MIT *)
module type S = sig val value : int val add : int -> int -> int end
module type Names = sig
  val __dict__ : int val x' : int val def : int val x_prime : int
end
let show n = print_int n; print_newline ()
let run (module M : S) x = M.add x M.value
let local seed =
  let cell = ref seed in
  let module M : S = struct
    let value = seed
    let add a b = incr cell; !cell + a + b
  end in
  (module M : S)
module type Exact = module type of External_unit
let exact = (module External_unit : Exact)
let narrow = (module External_unit : S)
let names = (module External_unit : Names)
module F (X : S) = struct
  let value = X.value + 1
  let add a b = X.add a b + value
end
let via_functor = (module F(External_unit) : S)
let anonymous = (module struct let value = 20 let add a b = a + b end : S)
let () =
  let module M = (val exact) in
  show (M.add 1 2);
  show (run narrow 3);
  show (run via_functor 4);
  show (run anonymous 5);
  let module N = (val names : Names) in
  show N.__dict__; show N.x'; show N.def; show N.x_prime;
  let module Alias = External_unit in
  show Alias.value;
  let module LocalF (X : S) = struct let value = X.add 2 3 end in
  let module R = LocalF(External_unit) in show R.value
let () =
  let packed = local 30 in
  show (run packed 1); show (run packed 1);
  let modules = [local 1; narrow; anonymous; via_functor] in
  let rec dispatch = function
    | [] -> ()
    | m :: rest -> show (run m 2); dispatch rest
  in dispatch modules;
  let chosen = Some (local 40) in
  match chosen with None -> () | Some m -> show (run m 2)
let () =
  let saved = ref [] in
  for i = 1 to 3 do
    let module M = struct
      let value = i
      let state = ref (i * 10)
      let add a b = incr state; !state + a + b + i
    end in
    saved := (module M : S) :: !saved
  done;
  let rec dispatch = function
    | [] -> () | m :: rest -> show (run m 0); show (run m 0); dispatch rest
  in dispatch !saved
module type Abstract = sig type t val value : t val f : t -> int end
let abstract (type a) (module M : Abstract with type t = a) (x : a) = M.f x
let () =
  let module M = struct type t = int let value = 9 let f x = x + 1 end in
  show (abstract (module M) M.value)
type holder = { packed : (module S) }
let () =
  let holder = {packed = local 50} in
  let pair = (holder.packed, anonymous) in
  let closure () = fst pair in
  let module M = (val closure () : S) in
  let partial = M.add 3 in
  show (partial 4)
module type E = sig exception E of int val raise_it : unit -> unit end
let exception_pack () =
  let module M = struct exception E of int let raise_it () = raise (E 17) end in
  (module M : E)
let () =
  let module M = (val exception_pack () : E) in
  let module N = (val exception_pack () : E) in
  (try M.raise_it () with N.E _ -> show 0 | M.E n -> show n)
