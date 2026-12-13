<!-- SPDX-License-Identifier: MIT -->
# Python Stdlib status

This is the **planned M5 target**, not the current M4 implementation status.
At the NAT-801 baseline there is no `stdlib-py/` build; Python still uses temporary
prelude implementations. NAT-812 removes those shims.

The selected source directory is [compiler/jscomp/stdlib/](../compiler/jscomp/stdlib/),
pinned to Melange `ddc1436070616766f45e5000b7822c7156c36515` (7.0.1-53) with
OCaml 5.3.0; see the [source pin](../compiler/UPSTREAM.md).
Every immediate `.ml`/`.mli` source, including `.cppo.ml`/`.cppo.mli`, contributes
to one compilation unit: pair implementation and interface, strip `.cppo`,
and capitalize the first character only. Generated build files, Dune rules and
the alias-expansion AWK script are not additional source modules.

`supported` means planned compiled support for the selected API; `partial`
means compiled with the stated limits; `stub` means compiled dependency support
with only the stated sequential/system behavior; `unsupported` means no selected
Python module. No module is marked `compiled` yet. The implementation issues
must update successful rows to `compiled`, preserving the documented limits,
before NAT-817 generates its import list. The exit column identifies **every**
planned import, including internal dependencies and stubs. NAT-817 defines no
separate fixed list: it imports all compiled modules and runs List, Array,
String and Hashtbl tests in the same CI run.

NAT-803 owns the separate Dune/interface build for the selected subset; NAT-804
owns replacement of used JS fragments; NAT-805 owns the generated primitive
report. Each row names the issue responsible for module compilation or scope
exclusion. NAT-815 owns Mt, NAT-816 owns the four ported test files, and NAT-817
owns import verification; these test issues add no Stdlib source modules.

## Source modules

| Module | Source file(s) | Planned M5 status | Controlling issue | M5 exit (NAT-817) | Rationale / limits |
| --- | --- | --- | --- | --- | --- |
| Arg | [arg.ml](../compiler/jscomp/stdlib/arg.ml), [arg.mli](../compiler/jscomp/stdlib/arg.mli) | unsupported | [NAT-801] | no | Command-line parser is outside the selected M5 subset; no port/test owner. |
| Array | [array.cppo.ml](../compiler/jscomp/stdlib/array.cppo.ml), [array.mli](../compiler/jscomp/stdlib/array.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| ArrayLabels | [arrayLabels.ml](../compiler/jscomp/stdlib/arrayLabels.ml), [arrayLabels.mli](../compiler/jscomp/stdlib/arrayLabels.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Atomic | [atomic.cppo.ml](../compiler/jscomp/stdlib/atomic.cppo.ml), [atomic.cppo.mli](../compiler/jscomp/stdlib/atomic.cppo.mli) | stub | [NAT-813] | yes | Sequential cells via CamlinternalAtomic only; no cross-thread atomicity or memory-order guarantees. |
| Bool | [bool.cppo.ml](../compiler/jscomp/stdlib/bool.cppo.ml), [bool.mli](../compiler/jscomp/stdlib/bool.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Buffer | [buffer.ml](../compiler/jscomp/stdlib/buffer.ml), [buffer.mli](../compiler/jscomp/stdlib/buffer.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Bytes | [bytes.ml](../compiler/jscomp/stdlib/bytes.ml), [bytes.mli](../compiler/jscomp/stdlib/bytes.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| BytesLabels | [bytesLabels.ml](../compiler/jscomp/stdlib/bytesLabels.ml), [bytesLabels.mli](../compiler/jscomp/stdlib/bytesLabels.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Callback | [callback.ml](../compiler/jscomp/stdlib/callback.ml), [callback.mli](../compiler/jscomp/stdlib/callback.mli) | unsupported | [NAT-801] | no | Native C callback registration has no Python-target embedding contract. |
| CamlinternalAtomic | [camlinternalAtomic.ml](../compiler/jscomp/stdlib/camlinternalAtomic.ml), [camlinternalAtomic.mli](../compiler/jscomp/stdlib/camlinternalAtomic.mli) | stub | [NAT-812] | yes | Required before Stdlib: sequential mutable cells and identity CAS only. Remove JS-only mel.config for Python; no synchronization guarantees. |
| CamlinternalFormat | [camlinternalFormat.cppo.ml](../compiler/jscomp/stdlib/camlinternalFormat.cppo.ml), [camlinternalFormat.mli](../compiler/jscomp/stdlib/camlinternalFormat.mli) | supported | [NAT-814] | yes | Formatting implementation; needs NAT-810 numeric text and NAT-809 channel output. |
| CamlinternalFormatBasics | [camlinternalFormatBasics.ml](../compiler/jscomp/stdlib/camlinternalFormatBasics.ml), [camlinternalFormatBasics.mli](../compiler/jscomp/stdlib/camlinternalFormatBasics.mli) | supported | [NAT-814] | yes | Formatting implementation; needs NAT-810 numeric text and NAT-809 channel output. |
| CamlinternalLazy | [camlinternalLazy.ml](../compiler/jscomp/stdlib/camlinternalLazy.ml), [camlinternalLazy.mli](../compiler/jscomp/stdlib/camlinternalLazy.mli) | unsupported | [NAT-801] | no | Upstream lazy forcing inspects Obj tags and uses JS representation casts; no M5 library port/test owner. |
| CamlinternalMod | [camlinternalMod.cppo.ml](../compiler/jscomp/stdlib/camlinternalMod.cppo.ml), [camlinternalMod.cppo.mli](../compiler/jscomp/stdlib/camlinternalMod.cppo.mli) | unsupported | [NAT-801] | no | Recursive-module support uses Obj heap operations and CamlinternalOO dummy classes; outside the selected M5 library subset. |
| CamlinternalOO | [camlinternalOO.cppo.ml](../compiler/jscomp/stdlib/camlinternalOO.cppo.ml), [camlinternalOO.cppo.mli](../compiler/jscomp/stdlib/camlinternalOO.cppo.mli) | unsupported | [NAT-801] | no | JS object runtime needs NAT-804 preprocessing, but M5 selects no OO library port/tests. |
| Char | [char.ml](../compiler/jscomp/stdlib/char.ml), [char.mli](../compiler/jscomp/stdlib/char.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Complex | [complex.ml](../compiler/jscomp/stdlib/complex.ml), [complex.mli](../compiler/jscomp/stdlib/complex.mli) | unsupported | [NAT-801] | no | Complex arithmetic is outside the selected M5 subset; no port/test owner. |
| Digest | [digest.ml](../compiler/jscomp/stdlib/digest.ml), [digest.mli](../compiler/jscomp/stdlib/digest.mli) | unsupported | [NAT-801] | no | Native digest and file hashing primitives have no selected Python implementation. |
| Domain | [domain.ml](../compiler/jscomp/stdlib/domain.ml), [domain.mli](../compiler/jscomp/stdlib/domain.mli) | stub | [NAT-813] | yes | Only single-domain DLS and main-domain identity for Hashtbl/Random; replace upstream Js.Promise implementation. No spawning, joining or parallel execution. |
| Dynarray | [dynarray.cppo.ml](../compiler/jscomp/stdlib/dynarray.cppo.ml), [dynarray.cppo.mli](../compiler/jscomp/stdlib/dynarray.cppo.mli) | unsupported | [NAT-801] | no | Resizable arrays exceed NAT-811 fixed-array scope; no M5 port/test owner. |
| Either | [either.ml](../compiler/jscomp/stdlib/either.ml), [either.mli](../compiler/jscomp/stdlib/either.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Ephemeron | [ephemeron.ml](../compiler/jscomp/stdlib/ephemeron.ml), [ephemeron.mli](../compiler/jscomp/stdlib/ephemeron.mli) | unsupported | [NAT-801] | no | OCaml key/data GC reachability does not map to ordinary Python dictionaries. |
| Filename | [filename.cppo.ml](../compiler/jscomp/stdlib/filename.cppo.ml), [filename.mli](../compiler/jscomp/stdlib/filename.mli) | unsupported | [NAT-801] | no | Platform paths and temporary files exceed the NAT-809 required system subset. |
| Float | [float.cppo.ml](../compiler/jscomp/stdlib/float.cppo.ml), [float.cppo.mli](../compiler/jscomp/stdlib/float.cppo.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Format | [format.ml](../compiler/jscomp/stdlib/format.ml), [format.mli](../compiler/jscomp/stdlib/format.mli) | partial | [NAT-814] | yes | Selected formatter operations and vertical-box example from NAT-814; native runtime/channel integrations beyond those operations are not promised. |
| Fun | [fun.ml](../compiler/jscomp/stdlib/fun.ml), [fun.mli](../compiler/jscomp/stdlib/fun.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Gc | [gc.ml](../compiler/jscomp/stdlib/gc.ml), [gc.mli](../compiler/jscomp/stdlib/gc.mli) | unsupported | [NAT-801] | no | OCaml collector controls, statistics, alarms and finalizers cannot expose equivalent Python GC semantics. |
| Hashtbl | [hashtbl.cppo.ml](../compiler/jscomp/stdlib/hashtbl.cppo.ml), [hashtbl.mli](../compiler/jscomp/stdlib/hashtbl.mli) | supported | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Iarray | [iarray.cppo.ml](../compiler/jscomp/stdlib/iarray.cppo.ml), [iarray.cppo.mli](../compiler/jscomp/stdlib/iarray.cppo.mli) | unsupported | [NAT-801] | no | Immutable arrays exceed NAT-811 selected array operations; no M5 port/test owner. |
| In_channel | [in_channel.cppo.ml](../compiler/jscomp/stdlib/in_channel.cppo.ml), [in_channel.cppo.mli](../compiler/jscomp/stdlib/in_channel.cppo.mli) | unsupported | [NAT-801] | no | Full input convenience API exceeds NAT-809 output/flush scope; input primitives are not selected. |
| Int | [int.ml](../compiler/jscomp/stdlib/int.ml), [int.mli](../compiler/jscomp/stdlib/int.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Int32 | [int32.ml](../compiler/jscomp/stdlib/int32.ml), [int32.mli](../compiler/jscomp/stdlib/int32.mli) | supported | [NAT-812] | yes | Numeric prelude dependency; signed-width arithmetic and text need NAT-808 and NAT-810. |
| Int64 | [int64.ml](../compiler/jscomp/stdlib/int64.ml), [int64.mli](../compiler/jscomp/stdlib/int64.mli) | supported | [NAT-812] | yes | Numeric prelude dependency; signed-width arithmetic and text need NAT-808 and NAT-810. |
| Lazy | [lazy.ml](../compiler/jscomp/stdlib/lazy.ml), [lazy.mli](../compiler/jscomp/stdlib/lazy.mli) | unsupported | [NAT-801] | no | Lazy module API is outside the selected NAT-812 prelude list; CamlinternalLazy requires unported Obj heap-tag behavior. |
| Lexing | [lexing.cppo.ml](../compiler/jscomp/stdlib/lexing.cppo.ml), [lexing.mli](../compiler/jscomp/stdlib/lexing.mli) | unsupported | [NAT-801] | no | Native lexer-engine primitives are outside the M5 core runtime subset. |
| List | [list.ml](../compiler/jscomp/stdlib/list.ml), [list.mli](../compiler/jscomp/stdlib/list.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| ListLabels | [listLabels.ml](../compiler/jscomp/stdlib/listLabels.ml), [listLabels.mli](../compiler/jscomp/stdlib/listLabels.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Map | [map.ml](../compiler/jscomp/stdlib/map.ml), [map.mli](../compiler/jscomp/stdlib/map.mli) | supported | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Marshal | [marshal.ml](../compiler/jscomp/stdlib/marshal.ml), [marshal.mli](../compiler/jscomp/stdlib/marshal.mli) | unsupported | [NAT-801] | no | OCaml heap/binary serialization and closures are incompatible with Python values; explicitly excluded from release. |
| MoreLabels | [moreLabels.ml](../compiler/jscomp/stdlib/moreLabels.ml), [moreLabels.mli](../compiler/jscomp/stdlib/moreLabels.mli) | supported | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Mutex | [mutex.ml](../compiler/jscomp/stdlib/mutex.ml), [mutex.mli](../compiler/jscomp/stdlib/mutex.mli) | stub | [NAT-813] | yes | Only a no-op local lock for single-thread Domain.DLS initialization; no blocking or thread exclusion. |
| Obj | [obj.ml](../compiler/jscomp/stdlib/obj.ml), [obj.mli](../compiler/jscomp/stdlib/obj.mli) | unsupported | [NAT-801] | no | Unsafe heap tags/fields and representation casts cannot be promised for Python dict/list values. |
| Oo | [oo.ml](../compiler/jscomp/stdlib/oo.ml), [oo.mli](../compiler/jscomp/stdlib/oo.mli) | unsupported | [NAT-801] | no | Object copying/identity helpers depend on unported CamlinternalOO machinery. |
| Option | [option.ml](../compiler/jscomp/stdlib/option.ml), [option.mli](../compiler/jscomp/stdlib/option.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Out_channel | [out_channel.cppo.ml](../compiler/jscomp/stdlib/out_channel.cppo.ml), [out_channel.cppo.mli](../compiler/jscomp/stdlib/out_channel.cppo.mli) | unsupported | [NAT-801] | no | Full convenience API, seeking and binary modes exceed NAT-809 output/flush scope. |
| Pair | [pair.ml](../compiler/jscomp/stdlib/pair.ml), [pair.mli](../compiler/jscomp/stdlib/pair.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Parsing | [parsing.cppo.ml](../compiler/jscomp/stdlib/parsing.cppo.ml), [parsing.mli](../compiler/jscomp/stdlib/parsing.mli) | unsupported | [NAT-801] | no | Native parser-engine primitives are outside the selected Python runtime. |
| Pqueue | [pqueue.ml](../compiler/jscomp/stdlib/pqueue.ml), [pqueue.mli](../compiler/jscomp/stdlib/pqueue.mli) | unsupported | [NAT-801] | no | Priority queues exceed the five selected NAT-813 containers; no M5 port/test owner. |
| Printexc | [printexc.cppo.ml](../compiler/jscomp/stdlib/printexc.cppo.ml), [printexc.mli](../compiler/jscomp/stdlib/printexc.mli) | partial | [NAT-812] | yes | Exception names/printing only; native runtime backtrace introspection is outside the Python representation. JS fragments need NAT-804. |
| Printf | [printf.ml](../compiler/jscomp/stdlib/printf.ml), [printf.mli](../compiler/jscomp/stdlib/printf.mli) | supported | [NAT-814] | yes | Formatting implementation; needs NAT-810 numeric text and NAT-809 channel output. |
| Queue | [queue.ml](../compiler/jscomp/stdlib/queue.ml), [queue.mli](../compiler/jscomp/stdlib/queue.mli) | supported | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Random | [random.cppo.ml](../compiler/jscomp/stdlib/random.cppo.ml), [random.cppo.mli](../compiler/jscomp/stdlib/random.cppo.mli) | partial | [NAT-813] | yes | Required for Hashtbl; replace Math.random in NAT-804. Seeded states selected; no cryptographic randomness or native domain splitting promise. |
| Repr | [repr.ml](../compiler/jscomp/stdlib/repr.ml), [repr.mli](../compiler/jscomp/stdlib/repr.mli) | unsupported | [NAT-801] | no | Comparison facade is outside the selected NAT-812 prelude list; equivalent selected operators live in Stdlib, with no separate M5 Repr port/test owner. |
| Result | [result.ml](../compiler/jscomp/stdlib/result.ml), [result.mli](../compiler/jscomp/stdlib/result.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Scanf | [scanf.ml](../compiler/jscomp/stdlib/scanf.ml), [scanf.mli](../compiler/jscomp/stdlib/scanf.mli) | unsupported | [NAT-801] | no | Input scanning exceeds NAT-814 Printf/Format scope and needs unselected input primitives. |
| Seq | [seq.ml](../compiler/jscomp/stdlib/seq.ml), [seq.mli](../compiler/jscomp/stdlib/seq.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Set | [set.ml](../compiler/jscomp/stdlib/set.ml), [set.mli](../compiler/jscomp/stdlib/set.mli) | supported | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Stack | [stack.ml](../compiler/jscomp/stdlib/stack.ml), [stack.mli](../compiler/jscomp/stdlib/stack.mli) | supported | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| StdLabels | [stdLabels.ml](../compiler/jscomp/stdlib/stdLabels.ml), [stdLabels.mli](../compiler/jscomp/stdlib/stdLabels.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Std_exit | [std_exit.ml](../compiler/jscomp/stdlib/std_exit.ml), [std_exit.mli](../compiler/jscomp/stdlib/std_exit.mli) | partial | [NAT-812] | yes | Exit-time channel flushing via NAT-809 only; native runtime shutdown hooks are outside scope. |
| Stdlib | [stdlib.cppo.ml](../compiler/jscomp/stdlib/stdlib.cppo.ml), [stdlib.cppo.mli](../compiler/jscomp/stdlib/stdlib.cppo.mli) | partial | [NAT-812] | yes | Selected prelude API only; Marshal input/output, unsafe heap operations and full native channel APIs remain excluded. Runtime dependencies land before compilation. |
| String | [string.ml](../compiler/jscomp/stdlib/string.ml), [string.mli](../compiler/jscomp/stdlib/string.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| StringLabels | [stringLabels.ml](../compiler/jscomp/stdlib/stringLabels.ml), [stringLabels.mli](../compiler/jscomp/stdlib/stringLabels.mli) | supported | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Sys | [sys.cppo.ml](../compiler/jscomp/stdlib/sys.cppo.ml), [sys.cppo.mli](../compiler/jscomp/stdlib/sys.cppo.mli) | stub | [NAT-809] | yes | Only getenv, argv, time, exit, file_exists and required platform constants; signals, process control and other native system operations are outside the selected runtime. |
| Type | [type.ml](../compiler/jscomp/stdlib/type.ml), [type.mli](../compiler/jscomp/stdlib/type.mli) | unsupported | [NAT-801] | no | Type equality-witness/identifier library is outside the selected M5 subset; no port/test owner. |
| Uchar | [uchar.ml](../compiler/jscomp/stdlib/uchar.ml), [uchar.mli](../compiler/jscomp/stdlib/uchar.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Unit | [unit.ml](../compiler/jscomp/stdlib/unit.ml), [unit.mli](../compiler/jscomp/stdlib/unit.mli) | supported | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Weak | [weak.ml](../compiler/jscomp/stdlib/weak.ml), [weak.mli](../compiler/jscomp/stdlib/weak.mli) | unsupported | [NAT-801] | no | OCaml weak heap slots and GC clearing have no equivalent selected Python runtime implementation. |

## Libraries absent from the selected directory

These exclusions are not extra rows in the source inventory. The pinned
compiler-libs subtree supplies the compiler frontend, not these runtime library
implementations. These libraries have no implementation in the selected Stdlib
directory or elsewhere in this pinned source tree.

| Library | Planned M5 status | Controlling issue | Reason |
| --- | --- | --- | --- |
| Unix | unsupported | [NAT-801] | OS descriptors, processes and sockets require separate bindings; explicitly outside release scope. |
| Str | unsupported | [NAT-801] | OCaml regex-engine primitives are unimplemented; Python regex semantics are not a drop-in replacement. |
| Dynlink | unsupported | [NAT-801] | Native bytecode/plugin loading cannot load generated Python modules. |
| Thread | unsupported | [NAT-801] | Systhreads scheduling and runtime locks are outside the single-threaded target. |
| Condition | unsupported | [NAT-801] | Waiting/signalling needs thread/lock semantics absent from the sequential stubs. |
| Semaphore | unsupported | [NAT-801] | Blocking concurrency primitives are outside the single-threaded runtime contract. |
| Effect | unsupported | [NAT-801] | Effect handlers and continuation capture/resume need runtime stack support absent from the Python backend; explicitly excluded. |

## Limited single-threaded runtime primitives

This planning map is not the generated completeness report. NAT-805 must collect
actual post-preprocessing `Pccall` names, including units unable to emit Python.
Names include families and candidate native branches; preprocessing can remove
calls or replace them with OCaml/Python code. Unresolved calls must be implemented
by their runtime owner or a separate issue before a module is marked compiled.

| Users | Required behavior / candidate primitives | Owner |
| --- | --- | --- |
| String, Bytes, Buffer, Char, Stdlib | Byte-oriented create/get/set/blit/sub/fill and encoded conversions: `caml_create_bytes`, `caml_blit_bytes`, `caml_blit_string`, `caml_bytes_*`, `caml_string_*`, Lam byte loads/stores and checked bounds. | [NAT-806] |
| Stdlib, Hashtbl, Map, Set | `caml_equal`, `caml_compare`, relational variants, `caml_min`, `caml_max`, `caml_hash`; OCaml field order, NaN/functions and process-stable hashes. | [NAT-807] |
| Array, labelled arrays, Int64, Random | Array creation/sub/append/concat/blit/fill and Lam get/set; `caml_int64_*` arithmetic, shifts, bit conversions and signed wraparound. | [NAT-808] |
| Stdlib, Sys, Printf, Format, Std_exit | Python channels: `caml_ml_open_descriptor_in`, `caml_ml_open_descriptor_out`, `caml_ml_output`, `caml_ml_output_*`, `caml_ml_flush`, `caml_ml_out_channels_list`; `caml_sys_getenv`, `caml_sys_argv`, `caml_sys_time`, `caml_sys_exit`, `caml_sys_file_exists`. Output/flush and exit-time flush selected; full input/seek/Marshal channels are not promised. | [NAT-809] |
| Int, Int32, Int64, Float, Stdlib, formatting internals | `caml_format_int`, `caml_format_float`, width-specific formatting/parsing, `caml_int_of_string`, `caml_float_of_string`; prefixes, separators, negative zero, hex floats and native reference results. | [NAT-810] |
| CamlinternalAtomic, Atomic, Stdlib, Hashtbl | Sequential make/get/set/exchange/identity-CAS/fetch-add. This pin uses OCaml mutable cells, `%eq` and `%addint`; account for prelude `%atomic_load`/CAS and any surviving `caml_atomic_*` without promising synchronization. | [NAT-805] report; [NAT-812] prelude; [NAT-813] stub |
| Domain.DLS, Mutex, Hashtbl, Random | One lazy per-key value, main-domain identity, no-op local locks. Any surviving `caml_ml_domain_unique_token` / single-domain hook needs a local identity token, never a spawned domain. Replace this pin's Js.Promise implementation and JS random seeding. | [NAT-805] report; [NAT-804] fragments; [NAT-813] dependencies |

No atomic, domain, lock, effect, GC or unsafe heap primitive implies native
concurrency or heap compatibility. Run [the checker](../scripts/check-stdlib-status.py)
with `python3 scripts/check-stdlib-status.py`; `make test` runs it and the mutation
tests. It checks coverage, source links, statuses, owners, reasons, exclusions and
the M5 import selection.

[NAT-801]: https://linear.app/scull7/issue/NAT-801
[NAT-803]: https://linear.app/scull7/issue/NAT-803
[NAT-804]: https://linear.app/scull7/issue/NAT-804
[NAT-805]: https://linear.app/scull7/issue/NAT-805
[NAT-806]: https://linear.app/scull7/issue/NAT-806
[NAT-807]: https://linear.app/scull7/issue/NAT-807
[NAT-808]: https://linear.app/scull7/issue/NAT-808
[NAT-809]: https://linear.app/scull7/issue/NAT-809
[NAT-810]: https://linear.app/scull7/issue/NAT-810
[NAT-811]: https://linear.app/scull7/issue/NAT-811
[NAT-812]: https://linear.app/scull7/issue/NAT-812
[NAT-813]: https://linear.app/scull7/issue/NAT-813
[NAT-814]: https://linear.app/scull7/issue/NAT-814
[NAT-815]: https://linear.app/scull7/issue/NAT-815
[NAT-816]: https://linear.app/scull7/issue/NAT-816
[NAT-817]: https://linear.app/scull7/issue/NAT-817
