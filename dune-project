(lang dune 3.21)
; SPDX-License-Identifier: MIT
(using directory-targets 0.1)
(name melange-python)
(version 0.1.0)
(generate_opam_files true)
(source (github sycamore-hq/melange-python))
(authors "Nathan Sculli")
(maintainers "Nathan Sculli <nathan@omen.ai>")
(homepage "https://github.com/sycamore-hq/melange-python")
(bug_reports "https://github.com/sycamore-hq/melange-python/issues")
(license "LGPL-2.1-or-later")
(package
 (name melange-python)
 (synopsis "OCaml-to-Python compiler backend built on Melange")
 (description "Compile OCaml to Python 3.12 or newer with the Melange compiler.
Includes the melpy compiler and melpy-ppx rewriter, with an optional JavaScript target.
Includes the Python Stdlib, Belt, and melange_runtime import package.")
 (depends
  (ocaml (and (>= "5.3.0") (< "5.4")))
  (dune (= "3.24.2"))
  (cmdliner (= "2.1.2"))
  (cppo (and :build (= "1.8.0")))
  (dune-build-info (= "3.24.2"))
  (ppxlib (= "0.39.0"))
  (conf-python-3 :build)
  (menhirLib (= "20260209"))))
