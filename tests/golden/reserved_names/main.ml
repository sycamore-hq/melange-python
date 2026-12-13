(* SPDX-License-Identifier: MIT *)
let def = Sys.opaque_identity "def"
let from = Sys.opaque_identity "from"
let import = Sys.opaque_identity "import"
let case = Sys.opaque_identity "case"
let async = Sys.opaque_identity "async"
let await = Sys.opaque_identity "await"
let len = Sys.opaque_identity "len"
let int = Sys.opaque_identity "int"
let list = Sys.opaque_identity "list"
let range = Sys.opaque_identity "range"
let str = Sys.opaque_identity "str"
let x' = Sys.opaque_identity "prime"
let x'' = Sys.opaque_identity "double prime"
let x_prime = Sys.opaque_identity "literal prime"
let x_prime_ = Sys.opaque_identity "literal prime underscore"
let () =
  print_endline def;
  print_endline from;
  print_endline import;
  print_endline case;
  print_endline async;
  print_endline await;
  print_endline len;
  print_endline int;
  print_endline list;
  print_endline range;
  print_endline str;
  print_endline x';
  print_endline x'';
  print_endline x_prime;
  print_endline x_prime_;
  let x = Sys.opaque_identity "outer" in
  print_endline x;
  let x = Sys.opaque_identity "inner" in
  print_endline x;
  let x' = Sys.opaque_identity "local prime" in
  let x_prime = Sys.opaque_identity "local literal prime" in
  print_endline x';
  print_endline x_prime;
  let len = Sys.opaque_identity "local len" in
  print_endline len;
  let output = print_endline in
  let print_endline = Sys.opaque_identity "shadowed runtime" in
  let def = Sys.opaque_identity "local def" in
  output print_endline;
  output def
