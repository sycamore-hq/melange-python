(* SPDX-License-Identifier: MIT *)
external descriptor_out : int -> out_channel = "caml_ml_open_descriptor_out"
external output : out_channel -> string -> int -> int -> unit = "caml_ml_output"
external flush : out_channel -> unit = "caml_ml_flush"
external max_wosize : unit -> int = "%max_wosize"
external word_size : unit -> int = "%word_size"
external int_size : unit -> int = "%int_size"
external big_endian : unit -> bool = "%big_endian"
external unix : unit -> bool = "%ostype_unix"
external win32 : unit -> bool = "%ostype_win32"
external cygwin : unit -> bool = "%ostype_cygwin"
external backend : unit -> Sys.backend_type = "%backend_type"
external arguments : string array = "%sys_argv"
let () =
  let stdout = descriptor_out 1 in
  let stderr = descriptor_out 2 in
  output stdout "out:1\n" 0 6; flush stdout;
  output stderr "err:1\n" 0 6; flush stderr;
  output stdout "out:2\n" 0 6; flush stdout;
  output stderr "err:2\n" 0 6; flush stderr;
  assert (max_wosize () > 0);
  assert (word_size () >= 32);
  assert (int_size () >= 32);
  assert (not (big_endian ()));
  assert (unix ()); assert (not (win32 ())); assert (not (cygwin ()));
  ignore arguments;
  (match backend () with Native | Bytecode -> () | Other name -> assert (name = "Python"))
