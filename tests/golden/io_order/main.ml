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

let () =
  let hit = ref 0 in
  ignore (big_endian (incr hit));
  assert (!hit = 1);
  ignore (unix (incr hit));
  assert (!hit = 2);
  ignore (win32 (incr hit));
  assert (!hit = 3);
  ignore (backend (incr hit));
  assert (!hit = 4);
  ignore (word_size (incr hit));
  assert (!hit = 5);
  ignore (int_size (incr hit));
  assert (!hit = 6);
  ignore (max_wosize (incr hit));
  assert (!hit = 7);
  ignore (cygwin (incr hit));
  assert (!hit = 8);
  (try ignore (big_endian (raise Not_found)); assert false with Not_found -> ());
  assert (arguments == arguments)


external command : string -> int = "caml_sys_system_command"
let () = assert (command "kill -TERM $$" = 255)
