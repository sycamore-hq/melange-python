(* SPDX-License-Identifier: MIT *)
let check name ok = if not ok then failwith name else print_endline name
let () =
  let next = ref 0 in
  let large = List.init 100_000 (fun i -> assert (i = !next); incr next; i) in
  check "list large/order" (!next = 100_000 && List.length large = 100_000 && List.hd (List.rev large) = 99_999 && List.nth large 99_999 = 99_999);
  check "list init edges" (List.init 0 Fun.id = [] && (try ignore (List.init (-1) Fun.id); false with Invalid_argument s -> s = "List.init"));
  check "list map/filter/folds" (List.map succ [1;2;3] = [2;3;4] && List.filter (fun x -> x mod 2 = 1) [1;2;3] = [1;3] && List.fold_left (+) 0 [1;2;3] = 6 && List.fold_right (-) [1;2;3] 0 = 2);
  check "list concat/sort/assoc" (List.concat [[1];[2;3]] = [1;2;3] && List.sort compare [3;1;2] = [1;2;3] && List.assoc_opt 2 [1,"a";2,"b"] = Some "b");
  check "list split/combine/search/seq" (List.split (List.combine [1;2] [3;4]) = ([1;2],[3;4]) && List.mem 2 [1;2] && List.find_opt (fun x -> x > 1) [1;2] = Some 2 && List.partition (fun x -> x < 2) [1;2;3] = ([1],[2;3]) && List.of_seq (List.to_seq [1;2;3]) = [1;2;3]);
  let a = Array.init 4 succ in
  Array.set a 0 9;
  check "array init/get/set/map/fold" (Array.length a = 4 && Array.get a 0 = 9 && Array.map succ a = [|10;3;4;5|] && Array.fold_left (+) 0 a = 18);
  let b = Array.make 4 0 in
  Array.blit a 1 b 0 3;
  check "array make/blit/sub/concat/append" (b = [|2;3;4;0|] && Array.sub b 1 2 = [|3;4|] && Array.concat [b;[|5|]] = Array.append b [|5|]);
  Array.sort compare a;
  check "array sort/list" (Array.to_list a = [2;3;4;9] && Array.of_list [1;2] = [|1;2|]);
  check "string make/init/sub/concat/split" (String.make 3 'a' = "aaa" && String.init 3 (fun i -> Char.chr (97+i)) = "abc" && String.sub "abcd" 1 2 = "bc" && String.concat ":" ["a";"b"] = "a:b" && String.split_on_char ':' "a::b" = ["a";"";"b"]);
  check "string trim/escape/case/search" (String.trim " \ta\n" = "a" && String.escaped "a\n\"" = "a\\n\\\"" && String.uppercase_ascii "aZ" = "AZ" && String.lowercase_ascii "aZ" = "az" && String.index_opt "abc" 'b' = Some 1);
  check "string prefix/suffix/equal/compare" (String.starts_with ~prefix:"ab" "abc" && String.ends_with ~suffix:"bc" "abc" && String.equal "a" "a" && String.compare "a" "b" < 0);
  let b = Bytes.make 6 '.' in
  Bytes.set b 0 'a'; Bytes.blit_string "bc" 0 b 1 2;
  let c = Bytes.create 2 in
  Bytes.blit b 1 c 0 2; Bytes.fill b 3 2 'x';
  check "bytes make/create/get/set/blit/fill" (Bytes.get b 0 = 'a' && Bytes.to_string c = "bc" && Bytes.sub_string b 0 6 = "abcxx.");
  check "bytes cat/extend/conversions" (Bytes.to_string (Bytes.cat (Bytes.of_string "a") c) = "abc" && Bytes.sub_string (Bytes.extend c 1 1) 1 2 = "bc");
  let b = Buffer.create 1 in
  Buffer.add_char b 'a'; Buffer.add_string b "bc"; Buffer.add_substring b "-de-" 1 2; Buffer.add_bytes b (Bytes.of_string "f"); Buffer.add_utf_8_uchar b (Uchar.of_int 0xE9);
  check "buffer add/utf8/contents/sub/length" (Buffer.contents b = "abcdef\195\169" && Buffer.length b = 8 && Buffer.sub b 1 3 = "bcd");
  Buffer.clear b; check "buffer clear" (Buffer.contents b = "");
  Buffer.add_string b "reset"; Buffer.reset b; check "buffer reset" (Buffer.length b = 0);
  let next = ref 0 in
  let l = ListLabels.init ~len:100_000 ~f:(fun i -> assert (i = !next); incr next; i) in
  check "listlabels large/order" (!next = 100_000 && ListLabels.length l = 100_000 && ListLabels.hd (ListLabels.rev l) = 99_999);
  check "listlabels map/fold" (ListLabels.map ~f:succ [1;2] = [2;3] && ListLabels.fold_left ~f:(+) ~init:0 [1;2] = 3);
  let a = ArrayLabels.init 3 ~f:succ in
  check "arraylabels init/map/sub" (ArrayLabels.map ~f:succ a = [|2;3;4|] && ArrayLabels.sub a ~pos:1 ~len:2 = [|2;3|]);
  check "stringlabels sub/split" (StringLabels.sub "abc" ~pos:1 ~len:2 = "bc" && StringLabels.split_on_char ':' "a:b" = ["a";"b"]);
  let b = BytesLabels.make 3 '.' in
  BytesLabels.blit_string ~src:"abc" ~src_pos:0 ~dst:b ~dst_pos:0 ~len:3;
  check "byteslabels blit/sub" (BytesLabels.sub_string b ~pos:1 ~len:2 = "bc");
  let open StdLabels in
  check "stdlabels all facades" (List.map ~f:succ [1] = [2] && Array.init 2 ~f:succ = [|1;2|] && String.sub "abc" ~pos:0 ~len:1 = "a" && Bytes.to_string (Bytes.make 2 'x') = "xx")
