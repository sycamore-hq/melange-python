# SPDX-License-Identifier: MIT

Verify every compiled M5 unit from the manifest against the built output.

  $ env -u PYTHONPATH python3 ../../scripts/check-stdlib-status.py --imports --dist ../../stdlib-py/dist --verify-imports
  Compiled Stdlib modules: 45
  Array ArrayLabels Atomic Bool Buffer Bytes BytesLabels CamlinternalAtomic CamlinternalFormat CamlinternalFormatBasics CamlinternalLazy Char Domain Either Float Format Fun Hashtbl Int Int32 Int64 Lazy List ListLabels Map MoreLabels Mutex Option Pair Printexc Printf Queue Random Result Seq Set Stack StdLabels Std_exit Stdlib String StringLabels Sys Uchar Unit
  Imports passed: fresh interpreters, sorted and reverse order; no output
