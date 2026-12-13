#!/usr/bin/env python3
# Copyright (C) 2026 Nathan Sculli. SPDX-License-Identifier: MIT
"""Regenerate Python XID tables with CPython 3.12 (Unicode 15.0)."""
from pathlib import Path
import unicodedata
if unicodedata.unidata_version != '15.0.0':
    raise SystemExit("Run this generator with Python 3.12 (Unicode 15.0)")
root = Path(__file__).resolve().parent.parent
header=(root / 'compiler/jscomp/core/lam_compile_python.ml').read_text().split('(* Lower')[0]
def ranges(pred):
 out=[];start=None;last=None
 for n in range(0x110000):
  if pred(chr(n)):
   if start is None:start=n
   last=n
  elif start is not None:out.append((start,last));start=None
 if start is not None:out.append((start,last))
 return out
s=header+'''(* Unicode 15.0 XID properties, generated offline from CPython 3.12's
   Unicode database using str.isidentifier (PEP 3131). No runtime dependency.
   Underscore is included in start; continuation is tested after ASCII 'a'. *)
'''
for name,pred in [('start',lambda c:c.isidentifier()),('continue',lambda c:('a'+c).isidentifier())]:
 rs=ranges(pred);s+=f'let xid_{name} = [|\n'
 for i in range(0,len(rs),4):s+='  '+' '.join(f'(0x{a:x}, 0x{b:x});' for a,b in rs[i:i+4])+'\n'
 s+='|]\n\n'
s+='''let contains ranges n =
  let rec search lo hi =
    if lo > hi then false else
    let mid = (lo + hi) / 2 in
    let first, last = ranges.(mid) in
    if n < first then search lo (mid - 1)
    else if n > last then search (mid + 1) hi else true
  in
  search 0 (Array.length ranges - 1)

let valid s =
  let rec loop i =
    if i = String.length s then i > 0 else
    let decoded = String.get_utf_8_uchar s i in
    Uchar.utf_decode_is_valid decoded
    && contains (if i = 0 then xid_start else xid_continue)
         (Uchar.to_int (Uchar.utf_decode_uchar decoded))
    && loop (i + Uchar.utf_decode_length decoded)
  in
  loop 0
'''
(root / 'compiler/ppx/python_identifier.ml').write_text(s)
