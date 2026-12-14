(* SPDX-License-Identifier: MIT *)
let () =
  Printf.printf "%d|%i|%u|%x|%X|%o|%c|%b|%s\n" (-42) 17 42 255 255 63 'Z' true "hello";
  Printf.printf "%f|%.3f|%e|%g|%h|%H\n" 1.25 1.23456 12.5 12.5 1.5 1.5;
  Printf.printf "%ld|%Ld|%nd\n" (-123l) (-456L) 789n;
  Printf.printf "[%08d][%-8s][%+d][%#x][%*.*f][%.*d]\n" 42 "abc" 42 255 9 3 1.25 3 7;
  Printf.printf "%S|%C\n" "a\n\t\"\\\000\255" '\n';
  let printer out n = Printf.fprintf out "custom:%d" n in
  Printf.printf "%a|%t\n" printer 7 (fun out -> output_string out "thunk");
  print_endline (Printf.sprintf "sprintf:%d/%s" 3 "ok");
  print_endline (Printf.sprintf "%a|%t" (fun () n -> string_of_int n) 8 (fun () -> "string thunk"));
  let b = Buffer.create 16 in
  Printf.bprintf b "buffer:%d/%a" 4 (fun b n -> Buffer.add_string b (string_of_int n)) 5;
  print_endline (Buffer.contents b);
  Printf.ksprintf print_endline "continuation:%d" 6;
  Printf.fprintf stdout "fprintf:%d%!\n" 9;
  Printf.eprintf "stderr:%d/%s%!\n" 10 "ok"
