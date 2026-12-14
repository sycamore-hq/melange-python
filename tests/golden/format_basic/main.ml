(* SPDX-License-Identifier: MIT *)
let () =
  Format.printf "@[<v>%d@,%d@]@." 1 2;
  Format.printf "@[<h>horizontal@ space@ stays@]@.";
  let render box =
    Format.asprintf "%a" (fun fmt () ->
      Format.pp_set_margin fmt 12;
      Format.fprintf fmt box "alpha" "beta" "gamma") ()
  in
  print_endline (render "@[<hov 2>%s@ %s@ %s@]");
  print_endline (render "@[<hv>%s@ %s@ %s@]");
  print_endline (Format.asprintf "asprintf:%d/%a" 3 Format.pp_print_int 4);
  Format.kasprintf print_endline "kasprintf:%d" 5;
  Format.fprintf Format.std_formatter "fprintf:%a@."
    (Format.pp_print_list ~pp_sep:(fun fmt () -> Format.fprintf fmt ",") Format.pp_print_int) [1;2;3];
  let b = Buffer.create 16 in
  let fmt = Format.formatter_of_buffer b in
  Format.fprintf fmt "@[<v>buffer@,%d@]@?" 6;
  print_endline (Buffer.contents b);
  Format.eprintf "format stderr:%d@." 7;
  Format.set_margin 4;
  Format.printf "@[<hov>é@ é@]@.";
  Format.set_margin 6;
  Format.printf "@[<hov>€@ €@]@.";
  Format.set_margin 8;
  Format.printf "@[<hov>😀@ 😀@]@.";
  Format.set_margin 78;
  Format.fprintf Format.std_formatter "exit flush:%d" 8
