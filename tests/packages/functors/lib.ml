(* SPDX-License-Identifier: MIT *)
module Inst = Functor_unit.Make (External_arg)
module Again = Functor_unit.Make (External_arg)
module Other = struct let x = 100 let y = 200 end
module Full = Functor_unit.Pair (External_arg) (Other)
module Partial = Functor_unit.Pair (External_arg)
module Applied = Partial (Other)
module Nested = struct
  module Arg = struct let y = 4 let x = 3 end
end
module From_sub = Functor_unit.Make (Nested.Arg)
module From_result = Functor_unit.Make (struct
  let x = Inst.total
  let y = Inst.Sub.value
end)
module G1 = Functor_unit.Gen ()
module G2 = Functor_unit.Gen ()
module Named = Functor_unit.Names (External_arg)
module Named_again = Functor_unit.Names (Named)
module Included = struct include Functor_unit.Make (External_arg) end
module Direct = Functor_unit.Exact (External_arg)
module Local (X : Functor_unit.S) = struct
  module Inner = Functor_unit.Make (X)
  let value = Inner.total
end
module Local_result = Local (External_arg)
(* A functor result can itself satisfy the next functor's parameter signature. *)
module Result_result = Functor_unit.Consume (Inst)
