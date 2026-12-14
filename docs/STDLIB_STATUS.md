<!-- SPDX-License-Identifier: MIT -->
# Python Stdlib status

All 45 selected M5 units are compiled for Python, including the prelude,
collections, containers and formatting modules. The isolated
[build](../stdlib-py/README.md) publishes matching interfaces, Python modules
and CMJ metadata. NAT-804 removes JavaScript fragments from both preprocessed
source kinds; its [primitive handoff](../stdlib-py/PRIMITIVES.md) records runtime
calls. Interface builds alone do not mark a module compiled.

The selected source directory is [compiler/jscomp/stdlib/](../compiler/jscomp/stdlib/),
pinned to Melange `ddc1436070616766f45e5000b7822c7156c36515` (7.0.1-53) with
OCaml 5.3.0; see the [source pin](../compiler/UPSTREAM.md).
Every immediate `.ml`/`.mli` source, including `.cppo.ml`/`.cppo.mli`, contributes
to one compilation unit: pair implementation and interface, strip `.cppo`,
and capitalize the first character only. Generated build files, Dune rules and
the alias-expansion AWK script are not additional source modules.

`compiled` means that the selected Python API is built with the documented
limits; `unsupported` means no selected Python module. These are the only final
M5 statuses. Every exit `yes` row is compiled, and every `no` row is unsupported.
The exit column includes internal dependencies and modules with limited
sequential/system behavior. NAT-817 derives its sorted import list directly
from this table, checks exact coverage of the built output, and imports each
module in a fresh interpreter and in both sorted and reverse order. The same
Dune test run executes List, Array, String and Hashtbl tests.

NAT-803 owns the separate Dune/interface build for the selected subset; NAT-804
owns replacement of used JS fragments; NAT-805 owns the generated primitive
report. Each row names the issue responsible for module compilation or scope
exclusion. NAT-815 owns Mt, NAT-816 owns the four ported test files, and NAT-817
owns import verification; these test issues add no Stdlib source modules.

## Source modules

| Module | Source file(s) | Final M5 status | Controlling issue | M5 exit (NAT-817) | Rationale / limits |
| --- | --- | --- | --- | --- | --- |
| Arg | [arg.ml](../compiler/jscomp/stdlib/arg.ml), [arg.mli](../compiler/jscomp/stdlib/arg.mli) | unsupported | [NAT-801] | no | Command-line parser is outside the selected M5 subset; no port/test owner. |
| Array | [array.cppo.ml](../compiler/jscomp/stdlib/array.cppo.ml), [array.mli](../compiler/jscomp/stdlib/array.mli) | compiled | [NAT-811] | yes | NAT-812 compiles this prerequisite early for the prelude/Float dependency closure (order below); NAT-811 owns the complete API/collection verification and recursion limits. |
| ArrayLabels | [arrayLabels.ml](../compiler/jscomp/stdlib/arrayLabels.ml), [arrayLabels.mli](../compiler/jscomp/stdlib/arrayLabels.mli) | compiled | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Atomic | [atomic.cppo.ml](../compiler/jscomp/stdlib/atomic.cppo.ml), [atomic.cppo.mli](../compiler/jscomp/stdlib/atomic.cppo.mli) | compiled | [NAT-812] | yes | Required by Seq and Lazy before NAT-813: sequential make/get/set/exchange/identity-CAS/fetch-add via CamlinternalAtomic; no cross-thread atomicity or memory ordering. |
| Bool | [bool.cppo.ml](../compiler/jscomp/stdlib/bool.cppo.ml), [bool.mli](../compiler/jscomp/stdlib/bool.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Buffer | [buffer.ml](../compiler/jscomp/stdlib/buffer.ml), [buffer.mli](../compiler/jscomp/stdlib/buffer.mli) | compiled | [NAT-811] | yes | NAT-812 compiles this prerequisite early for the prelude/Float dependency closure (order below); NAT-811 owns the complete API/collection verification and recursion limits. |
| Bytes | [bytes.ml](../compiler/jscomp/stdlib/bytes.ml), [bytes.mli](../compiler/jscomp/stdlib/bytes.mli) | compiled | [NAT-811] | yes | NAT-812 compiles this prerequisite early for the prelude/Float dependency closure (order below); NAT-811 owns the complete API/collection verification and recursion limits. |
| BytesLabels | [bytesLabels.ml](../compiler/jscomp/stdlib/bytesLabels.ml), [bytesLabels.mli](../compiler/jscomp/stdlib/bytesLabels.mli) | compiled | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Callback | [callback.ml](../compiler/jscomp/stdlib/callback.ml), [callback.mli](../compiler/jscomp/stdlib/callback.mli) | unsupported | [NAT-801] | no | Native C callback registration has no Python-target embedding contract. |
| CamlinternalAtomic | [camlinternalAtomic.ml](../compiler/jscomp/stdlib/camlinternalAtomic.ml), [camlinternalAtomic.mli](../compiler/jscomp/stdlib/camlinternalAtomic.mli) | compiled | [NAT-812] | yes | Compile before Stdlib with -nopervasives; pin uses mutable v cells, %eq, %addint and %ignore. No JS config or domain-token primitive occurs in this module; no synchronization guarantees. |
| CamlinternalFormat | [camlinternalFormat.cppo.ml](../compiler/jscomp/stdlib/camlinternalFormat.cppo.ml), [camlinternalFormat.mli](../compiler/jscomp/stdlib/camlinternalFormat.mli) | compiled | [NAT-814] | yes | Formatting implementation; needs NAT-810 numeric text and NAT-809 channel output. |
| CamlinternalFormatBasics | [camlinternalFormatBasics.ml](../compiler/jscomp/stdlib/camlinternalFormatBasics.ml), [camlinternalFormatBasics.mli](../compiler/jscomp/stdlib/camlinternalFormatBasics.mli) | compiled | [NAT-812] | yes | Bootstrap format types required before Stdlib (-nopervasives); NAT-812 compiles them first. NAT-814 verifies their use by CamlinternalFormat/Printf/Format. |
| CamlinternalLazy | [camlinternalLazy.ml](../compiler/jscomp/stdlib/camlinternalLazy.ml), [camlinternalLazy.mli](../compiler/jscomp/stdlib/camlinternalLazy.mli) | compiled | [NAT-812] | yes | Required by Lazy: adapt LAZY_DONE/VAL fields and uncurried casts to Python lazy representation; remove this file’s mel.config/mel.as forms. Replace Obj-based indirect with sequential identity; no Obj library dependency or concurrent forcing guarantee. |
| CamlinternalMod | [camlinternalMod.cppo.ml](../compiler/jscomp/stdlib/camlinternalMod.cppo.ml), [camlinternalMod.cppo.mli](../compiler/jscomp/stdlib/camlinternalMod.cppo.mli) | unsupported | [NAT-801] | no | Recursive-module support uses Obj heap operations and CamlinternalOO dummy classes; outside the selected M5 library subset. |
| CamlinternalOO | [camlinternalOO.cppo.ml](../compiler/jscomp/stdlib/camlinternalOO.cppo.ml), [camlinternalOO.cppo.mli](../compiler/jscomp/stdlib/camlinternalOO.cppo.mli) | unsupported | [NAT-801] | no | JS object runtime needs NAT-804 preprocessing, but M5 selects no OO library port/tests. |
| Char | [char.ml](../compiler/jscomp/stdlib/char.ml), [char.mli](../compiler/jscomp/stdlib/char.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Complex | [complex.ml](../compiler/jscomp/stdlib/complex.ml), [complex.mli](../compiler/jscomp/stdlib/complex.mli) | unsupported | [NAT-801] | no | Complex arithmetic is outside the selected M5 subset; no port/test owner. |
| Digest | [digest.ml](../compiler/jscomp/stdlib/digest.ml), [digest.mli](../compiler/jscomp/stdlib/digest.mli) | unsupported | [NAT-801] | no | Full digest/file API has no M5 port; NAT-813 uses a private Python MD5 seed-mixing helper inside Random instead of importing Digest or In_channel. |
| Domain | [domain.ml](../compiler/jscomp/stdlib/domain.ml), [domain.mli](../compiler/jscomp/stdlib/domain.mli) | compiled | [NAT-813] | yes | Compile a replacement before Hashtbl and Format: single-domain DLS.new_key/get/set (ignore split_from_parent since no spawn), main-domain identity; at_exit forwards to Stdlib.at_exit, before_first_spawn accepts registration without executing it. Replace Js.Promise spawn/join with explicit unsupported errors; no Fun/List/Queue/Printexc dependency in stub. |
| Dynarray | [dynarray.cppo.ml](../compiler/jscomp/stdlib/dynarray.cppo.ml), [dynarray.cppo.mli](../compiler/jscomp/stdlib/dynarray.cppo.mli) | unsupported | [NAT-801] | no | Resizable arrays exceed NAT-811 fixed-array scope; no M5 port/test owner. |
| Either | [either.ml](../compiler/jscomp/stdlib/either.ml), [either.mli](../compiler/jscomp/stdlib/either.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Ephemeron | [ephemeron.ml](../compiler/jscomp/stdlib/ephemeron.ml), [ephemeron.mli](../compiler/jscomp/stdlib/ephemeron.mli) | unsupported | [NAT-801] | no | OCaml key/data GC reachability does not map to ordinary Python dictionaries. |
| Filename | [filename.cppo.ml](../compiler/jscomp/stdlib/filename.cppo.ml), [filename.mli](../compiler/jscomp/stdlib/filename.mli) | unsupported | [NAT-801] | no | Platform paths and temporary files exceed the NAT-809 required system subset. |
| Float | [float.cppo.ml](../compiler/jscomp/stdlib/float.cppo.ml), [float.cppo.mli](../compiler/jscomp/stdlib/float.cppo.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Format | [format.ml](../compiler/jscomp/stdlib/format.ml), [format.mli](../compiler/jscomp/stdlib/format.mli) | compiled | [NAT-814] | yes | Build after NAT-813 Domain/Queue/Stack: DLS.new_key/get/set, Domain.at_exit and top-level Domain.before_first_spawn must initialize safely in one domain. Selected formatter operations/vertical-box case; native/concurrent integration excluded. |
| Fun | [fun.ml](../compiler/jscomp/stdlib/fun.ml), [fun.mli](../compiler/jscomp/stdlib/fun.mli) | compiled | [NAT-812] | yes | Compile after reduced bootstrap Printexc (without Printf/Buffer/Array dependency); preserve protect exception behavior. |
| Gc | [gc.ml](../compiler/jscomp/stdlib/gc.ml), [gc.mli](../compiler/jscomp/stdlib/gc.mli) | unsupported | [NAT-801] | no | OCaml collector controls, statistics, alarms and finalizers cannot expose equivalent Python GC semantics. |
| Hashtbl | [hashtbl.cppo.ml](../compiler/jscomp/stdlib/hashtbl.cppo.ml), [hashtbl.mli](../compiler/jscomp/stdlib/hashtbl.mli) | compiled | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Iarray | [iarray.cppo.ml](../compiler/jscomp/stdlib/iarray.cppo.ml), [iarray.cppo.mli](../compiler/jscomp/stdlib/iarray.cppo.mli) | unsupported | [NAT-801] | no | Immutable arrays exceed NAT-811 selected array operations; no M5 port/test owner. |
| In_channel | [in_channel.cppo.ml](../compiler/jscomp/stdlib/in_channel.cppo.ml), [in_channel.cppo.mli](../compiler/jscomp/stdlib/in_channel.cppo.mli) | unsupported | [NAT-801] | no | Full input convenience API exceeds NAT-809 output/flush scope; input primitives are not selected. |
| Int | [int.ml](../compiler/jscomp/stdlib/int.ml), [int.mli](../compiler/jscomp/stdlib/int.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Int32 | [int32.ml](../compiler/jscomp/stdlib/int32.ml), [int32.mli](../compiler/jscomp/stdlib/int32.mli) | compiled | [NAT-812] | yes | Numeric prelude dependency; signed-width arithmetic and text need NAT-808 and NAT-810. |
| Int64 | [int64.ml](../compiler/jscomp/stdlib/int64.ml), [int64.mli](../compiler/jscomp/stdlib/int64.mli) | compiled | [NAT-812] | yes | Numeric prelude dependency; signed-width arithmetic and text need NAT-808 and NAT-810. |
| Lazy | [lazy.ml](../compiler/jscomp/stdlib/lazy.ml), [lazy.mli](../compiler/jscomp/stdlib/lazy.mli) | compiled | [NAT-812] | yes | Required by Seq.memoize: compile with Atomic and adapted CamlinternalLazy before Seq. Preserve from_fun/force, cached exceptions and Undefined; omit Mutexed from Python interface/implementation (native mutex/backtrace primitives). |
| Lexing | [lexing.cppo.ml](../compiler/jscomp/stdlib/lexing.cppo.ml), [lexing.mli](../compiler/jscomp/stdlib/lexing.mli) | unsupported | [NAT-801] | no | Native lexer-engine primitives are outside the M5 core runtime subset. |
| List | [list.ml](../compiler/jscomp/stdlib/list.ml), [list.mli](../compiler/jscomp/stdlib/list.mli) | compiled | [NAT-811] | yes | NAT-812 compiles this prerequisite early for the prelude/Float dependency closure (order below); NAT-811 owns the complete API/collection verification and recursion limits. |
| ListLabels | [listLabels.ml](../compiler/jscomp/stdlib/listLabels.ml), [listLabels.mli](../compiler/jscomp/stdlib/listLabels.mli) | compiled | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Map | [map.ml](../compiler/jscomp/stdlib/map.ml), [map.mli](../compiler/jscomp/stdlib/map.mli) | compiled | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Marshal | [marshal.ml](../compiler/jscomp/stdlib/marshal.ml), [marshal.mli](../compiler/jscomp/stdlib/marshal.mli) | unsupported | [NAT-801] | no | OCaml heap/binary serialization and closures are incompatible with Python values; explicitly excluded from release. |
| MoreLabels | [moreLabels.ml](../compiler/jscomp/stdlib/moreLabels.ml), [moreLabels.mli](../compiler/jscomp/stdlib/moreLabels.mli) | compiled | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Mutex | [mutex.ml](../compiler/jscomp/stdlib/mutex.ml), [mutex.mli](../compiler/jscomp/stdlib/mutex.mli) | compiled | [NAT-813] | yes | Single-threaded boolean lock: lock marks held, try_lock returns false until unlock; protect releases on success or exception. No blocking or cross-thread exclusion. |
| Obj | [obj.ml](../compiler/jscomp/stdlib/obj.ml), [obj.mli](../compiler/jscomp/stdlib/obj.mli) | unsupported | [NAT-801] | no | Unsafe heap tags/fields and representation casts cannot be promised for Python dict/list values. |
| Oo | [oo.ml](../compiler/jscomp/stdlib/oo.ml), [oo.mli](../compiler/jscomp/stdlib/oo.mli) | unsupported | [NAT-801] | no | Object copying/identity helpers depend on unported CamlinternalOO machinery. |
| Option | [option.ml](../compiler/jscomp/stdlib/option.ml), [option.mli](../compiler/jscomp/stdlib/option.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Out_channel | [out_channel.cppo.ml](../compiler/jscomp/stdlib/out_channel.cppo.ml), [out_channel.cppo.mli](../compiler/jscomp/stdlib/out_channel.cppo.mli) | unsupported | [NAT-801] | no | Full convenience API, seeking and binary modes exceed NAT-809 output/flush scope. |
| Pair | [pair.ml](../compiler/jscomp/stdlib/pair.ml), [pair.mli](../compiler/jscomp/stdlib/pair.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Parsing | [parsing.cppo.ml](../compiler/jscomp/stdlib/parsing.cppo.ml), [parsing.mli](../compiler/jscomp/stdlib/parsing.mli) | unsupported | [NAT-801] | no | Native parser-engine primitives are outside the selected Python runtime. |
| Pqueue | [pqueue.ml](../compiler/jscomp/stdlib/pqueue.ml), [pqueue.mli](../compiler/jscomp/stdlib/pqueue.mli) | unsupported | [NAT-801] | no | Priority queues exceed the five selected NAT-813 containers; no M5 port/test owner. |
| Printexc | [printexc.cppo.ml](../compiler/jscomp/stdlib/printexc.cppo.ml), [printexc.mli](../compiler/jscomp/stdlib/printexc.mli) | compiled | [NAT-812] | yes | Bootstrap names/printers and Fun.protect hooks: NAT-812 replaces Printf-based location/error text with direct Python/OCaml text, removes Array/Buffer trace-formatting paths, returns an empty opaque backtrace token and re-raises the same exception for raise_with_backtrace. Native trace introspection excluded; NAT-804 replaces JS forms. |
| Printf | [printf.ml](../compiler/jscomp/stdlib/printf.ml), [printf.mli](../compiler/jscomp/stdlib/printf.mli) | compiled | [NAT-814] | yes | Formatting implementation; needs NAT-810 numeric text and NAT-809 channel output. |
| Queue | [queue.ml](../compiler/jscomp/stdlib/queue.ml), [queue.mli](../compiler/jscomp/stdlib/queue.mli) | compiled | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Random | [random.cppo.ml](../compiler/jscomp/stdlib/random.cppo.ml), [random.cppo.mli](../compiler/jscomp/stdlib/random.cppo.mli) | compiled | [NAT-813] | yes | Hashtbl dependency: Python override ports OCaml 5.3 L64X128 and two-suffix MD5 seed mixing without Digest/In_channel. State splitting supported; no cryptographic or cross-thread guarantee. See NAT-813 audit below. |
| Repr | [repr.ml](../compiler/jscomp/stdlib/repr.ml), [repr.mli](../compiler/jscomp/stdlib/repr.mli) | unsupported | [NAT-801] | no | Comparison facade is outside the selected NAT-812 prelude list; equivalent selected operators live in Stdlib, with no separate M5 Repr port/test owner. |
| Result | [result.ml](../compiler/jscomp/stdlib/result.ml), [result.mli](../compiler/jscomp/stdlib/result.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Scanf | [scanf.ml](../compiler/jscomp/stdlib/scanf.ml), [scanf.mli](../compiler/jscomp/stdlib/scanf.mli) | unsupported | [NAT-801] | no | Input scanning exceeds NAT-814 Printf/Format scope and needs unselected input primitives. |
| Seq | [seq.ml](../compiler/jscomp/stdlib/seq.ml), [seq.mli](../compiler/jscomp/stdlib/seq.mli) | compiled | [NAT-812] | yes | Compile only after Either, Lazy/CamlinternalLazy and Atomic/CamlinternalAtomic. memoize needs Lazy.from_fun/force; once needs Atomic.make/exchange. |
| Set | [set.ml](../compiler/jscomp/stdlib/set.ml), [set.mli](../compiler/jscomp/stdlib/set.mli) | compiled | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| Stack | [stack.ml](../compiler/jscomp/stdlib/stack.ml), [stack.mli](../compiler/jscomp/stdlib/stack.mli) | compiled | [NAT-813] | yes | Container or labelled facade; hashing needs NAT-807 and single-domain dependencies below. |
| StdLabels | [stdLabels.ml](../compiler/jscomp/stdlib/stdLabels.ml), [stdLabels.mli](../compiler/jscomp/stdlib/stdLabels.mli) | compiled | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Std_exit | [std_exit.ml](../compiler/jscomp/stdlib/std_exit.ml), [std_exit.mli](../compiler/jscomp/stdlib/std_exit.mli) | compiled | [NAT-812] | yes | Exit-time channel flushing via NAT-809 only; native runtime shutdown hooks are outside scope. |
| Stdlib | [stdlib.cppo.ml](../compiler/jscomp/stdlib/stdlib.cppo.ml), [stdlib.cppo.mli](../compiler/jscomp/stdlib/stdlib.cppo.mli) | compiled | [NAT-812] | yes | Selected prelude API only; Marshal input/output, unsafe heap operations and full native channel APIs remain excluded. Runtime dependencies land before compilation. |
| String | [string.ml](../compiler/jscomp/stdlib/string.ml), [string.mli](../compiler/jscomp/stdlib/string.mli) | compiled | [NAT-811] | yes | NAT-812 compiles this prerequisite early for the prelude/Float dependency closure (order below); NAT-811 owns the complete API/collection verification and recursion limits. |
| StringLabels | [stringLabels.ml](../compiler/jscomp/stdlib/stringLabels.ml), [stringLabels.mli](../compiler/jscomp/stdlib/stringLabels.mli) | compiled | [NAT-811] | yes | Collection or labelled facade; verify common operations and document non-tail-recursive limits in NAT-811. |
| Sys | [sys.cppo.ml](../compiler/jscomp/stdlib/sys.cppo.ml), [sys.cppo.mli](../compiler/jscomp/stdlib/sys.cppo.mli) | compiled | [NAT-809] | yes | Bootstrap interface includes getenv, argv, time, exit, file_exists, max_string_length, word_size and other required platform constants, plus Sys.opaque_identity (%opaque) needed by CamlinternalLazy.force; signals, process control and other native system operations are outside the selected runtime. |
| Type | [type.ml](../compiler/jscomp/stdlib/type.ml), [type.mli](../compiler/jscomp/stdlib/type.mli) | unsupported | [NAT-801] | no | Type equality-witness/identifier library is outside the selected M5 subset; no port/test owner. |
| Uchar | [uchar.ml](../compiler/jscomp/stdlib/uchar.ml), [uchar.mli](../compiler/jscomp/stdlib/uchar.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Unit | [unit.ml](../compiler/jscomp/stdlib/unit.ml), [unit.mli](../compiler/jscomp/stdlib/unit.mli) | compiled | [NAT-812] | yes | Required prelude; runtime dependencies land before compilation. |
| Weak | [weak.ml](../compiler/jscomp/stdlib/weak.ml), [weak.mli](../compiler/jscomp/stdlib/weak.mli) | unsupported | [NAT-801] | no | OCaml weak heap slots and GC clearing have no equivalent selected Python runtime implementation. |

## Libraries absent from the selected directory

These exclusions are not extra rows in the source inventory. The pinned
compiler-libs subtree supplies the compiler frontend, not these runtime library
implementations. These libraries have no implementation in the selected Stdlib
directory or elsewhere in this pinned source tree.

| Library | Final M5 status | Controlling issue | Reason |
| --- | --- | --- | --- |
| Unix | unsupported | [NAT-801] | OS descriptors, processes and sockets require separate bindings; explicitly outside release scope. |
| Str | unsupported | [NAT-801] | OCaml regex-engine primitives are unimplemented; Python regex semantics are not a drop-in replacement. |
| Dynlink | unsupported | [NAT-801] | Native bytecode/plugin loading cannot load generated Python modules. |
| Thread | unsupported | [NAT-801] | Systhreads scheduling and runtime locks are outside the single-threaded target. |
| Condition | unsupported | [NAT-801] | Waiting/signalling needs thread/lock semantics absent from the sequential stubs. |
| Semaphore | unsupported | [NAT-801] | Blocking concurrency primitives are outside the single-threaded runtime contract. |
| Effect | unsupported | [NAT-801] | Effect handlers and continuation capture/resume need runtime stack support absent from the Python backend; explicitly excluded. |

## Dependency audit and build order

The audit ran `ocamldep -modules` on **both** implementations and interfaces of
all 68 units. For `.cppo` sources it first ran `cppo -D MELANGE -D
MELANGE_RELEASE_BUILD -V OCAML:5.3.0`, then restored the escaped predefined
identifiers as the pinned Dune rules do. The table below is the union for each
selected unit, intersected with source unit names (plus external `Js`). Local
functor parameters such as `Args` in Format/Printf are not compilation units.
All ordinary units also implicitly open Stdlib; CamlinternalAtomic and
CamlinternalFormatBasics precede it with `-nopervasives`.

These are **pinned-source edges**, not a claim that the current JS sources can
already compile on Python. Interfaces and runtime dependencies must be treated
separately. The following target-specific changes close the selected subset:

1. **NAT-803** builds dependency interfaces first with the upstream Stdlib
   alias-expansion/wrapping rules. Its Python signature and alias list must omit
   unsupported units, including the absent Effect alias. Supported aliases are
   signature/type dependencies, not eager initialization of every module in
   Stdlib. The executable bootstrap prelude needs only CamlinternalFormatBasics,
   CamlinternalAtomic and runtime operations; do not introduce runtime imports
   from it back into collections/formatting. NAT-812 preserves this separation
   when publishing the final prelude. This avoids a Stdlib-to-every-unit cycle.
2. **NAT-804/NAT-809** supply bootstrap Sys, including max_string_length,
   word_size and `Sys.opaque_identity` (`%opaque`) in both interface and
   implementation before CamlinternalLazy.force; **NAT-812** supplies reduced
   Printexc before Fun. Replace its `open Printf`, location `sprintf` calls and
   error `eprintf` calls with direct Python/OCaml text construction/output;
   strip Array/Buffer-dependent trace-formatting paths and matching signatures.
   Keep register_printer/to_string for Fun's top-level printer registration.
   For Fun.protect, get_raw_backtrace returns an empty opaque token and
   raise_with_backtrace re-raises the same exception; native trace data is
   explicitly unavailable. This removes Printexc's Printf/Buffer/Array edges
   without removing APIs that Fun calls, avoiding a wait for NAT-814.
3. **NAT-812** compiles sequential CamlinternalAtomic before Stdlib, then Atomic,
   and a Python CamlinternalLazy/Lazy pair after Sys. CamlinternalLazy's
   `indirect` becomes identity in a single thread, removing Obj tag inspection;
   preserve forcing, exception caching and recursive-force Undefined behavior.
   Lazy.Mutexed is omitted in both source and interface, so its native mutex
   and raw-backtrace primitives are not required. Either, Lazy and Atomic must
   exist **before Seq**, not first arrive with NAT-813. Uchar/Char, numeric units,
   Bool, Unit and Pair follow the prelude; Option and Result follow Seq.
4. **NAT-812** also builds the prerequisite collection implementations that
   Float needs: after Seq and Either, build Array and List; after Int/Char/Uchar,
   build Bytes; then String and Buffer. The audit shows no residual cycle in
   that order once the bootstrap cuts above are made. Float follows Array/List/
   Seq. This is prerequisite compilation within the prelude issue, not a promise
   that the collection verification issue has already passed. **NAT-811** owns
   complete collection/labelled builds, 20-operation coverage and recursion
   limits; it reuses the bootstrap artifacts. No NAT-812 work waits on NAT-811.
5. **NAT-813** builds Mutex and the single-domain replacement, Random, then
   Hashtbl; List/Seq suffice for Map/Set/Queue/Stack; MoreLabels follows them.
   The Domain replacement removes its original Js/Fun/List/Printexc/Queue
   edges in both implementation and interface, including promise-bearing
   spawn/join signatures; unsupported entry points must not expose Js types. Random's private MD5 helper removes the Digest edge, so there is no
   transitive requirement for Digest or In_channel.
6. **NAT-814** runs **after NAT-813**, even though its brief lists only NAT-810
   and NAT-811 as blockers: Format directly needs Domain, Queue and Stack.
   CamlinternalFormatBasics was bootstrapped for Stdlib; compile
   CamlinternalFormat after Buffer/Bytes/Char/Int/String, then Printf, then
   Format after all its table dependencies. NAT-814 owns final verification
   of both formatting internals and public formatting APIs. NAT-817 checks
   every selected import and the ported NAT-816 tests.

No selected target implementation may retain an import of an unsupported unit.
NAT-803/NAT-805 must re-run dependency/primitive collection after preprocessing;
a newly surviving edge needs an implementation or an explicit source/interface
replacement before the dependent module is marked compiled. This plan does not
claim that a source-level rename alone implements lazy forcing or channel I/O.

| Selected unit | Pinned explicit dependencies (.ml and .mli union) |
| --- | --- |
| Array | Seq |
| ArrayLabels | Array, Seq |
| Atomic | CamlinternalAtomic |
| Bool | Stdlib |
| Buffer | Bytes, Seq, String, Sys, Uchar |
| Bytes | Char, Int, Seq, Stdlib, Sys, Uchar |
| BytesLabels | Bytes, Seq, Uchar |
| CamlinternalAtomic | None |
| CamlinternalFormat | Buffer, Bytes, CamlinternalFormatBasics, Char, Int, String |
| CamlinternalFormatBasics | None |
| CamlinternalLazy | Obj, Sys |
| Char | None |
| Domain | Fun, Js, List, Mutex, Printexc, Queue |
| Either | None |
| Float | Array, List, Seq, Stdlib |
| Format | Array, Buffer, Bytes, CamlinternalFormat, CamlinternalFormatBasics, Domain, Either, Int, List, Queue, Seq, Stack, Stdlib, String, Uchar |
| Fun | Printexc |
| Hashtbl | Array, Atomic, Domain, Int, Random, Seq |
| Int | Stdlib, Sys |
| Int32 | Stdlib, Sys |
| Int64 | Stdlib |
| Lazy | Atomic, CamlinternalLazy |
| List | Either, Seq |
| ListLabels | Either, List, Seq |
| Map | List, Seq |
| MoreLabels | Hashtbl, Map, Seq, Set |
| Mutex | None |
| Option | Seq |
| Pair | None |
| Printexc | Array, Atomic, Buffer, Printf, Stdlib |
| Printf | Buffer, CamlinternalFormat, CamlinternalFormatBasics |
| Queue | Seq |
| Random | Array, Char, Digest, Int, Int32, Int64, Stdlib, String |
| Result | Seq |
| Seq | Atomic, Either, Lazy |
| Set | List, Seq |
| Stack | List, Seq |
| StdLabels | ArrayLabels, BytesLabels, ListLabels, StringLabels |
| Std_exit | None |
| Stdlib | Arg, Array, ArrayLabels, Atomic, Bool, Buffer, Bytes, BytesLabels, CamlinternalFormatBasics, Char, Complex, Digest, Domain, Dynarray, Either, Filename, Float, Format, Fun, Gc, Hashtbl, In_channel, Int, Int32, Int64, Lazy, Lexing, List, ListLabels, Map, Marshal, MoreLabels, Mutex, Obj, Oo, Option, Out_channel, Pair, Parsing, Pqueue, Printexc, Printf, Queue, Random, Repr, Result, Scanf, Seq, Set, Stack, StdLabels, String, StringLabels, Sys, Type, Uchar, Unit, Weak |
| String | Array, Bytes, Char, Int, List, Seq, Stdlib, Uchar |
| StringLabels | Seq, String, Uchar |
| Sys | None |
| Uchar | Char, Stdlib |
| Unit | None |

## Limited single-threaded runtime primitives

The names in the **pinned spelling** column below were checked against the
linked source files. A percent-prefixed compiler primitive is distinct from a
runtime dispatch entry. Only the explicitly labelled **planned runtime** column
names entries from the M5 issue briefs that do not occur literally in the pin.
NAT-805 must collect the actual Python-preprocessed `Pccall` names, including
units unable to emit Python, and account for calls replaced by OCaml/Python.

| Users / source evidence | Pinned spelling and required behavior | Planned runtime / owner |
| --- | --- | --- |
| [Bytes](../compiler/jscomp/stdlib/bytes.ml), [String](../compiler/jscomp/stdlib/string.ml), Buffer | `caml_create_bytes`, `caml_fill_bytes`, `caml_blit_bytes`, `caml_blit_string`, `caml_bytes_equal`, `caml_string_equal`, `%bytes_safe_get`, `%bytes_safe_set`, `%string_safe_get`, `%bytes_to_string`, `%bytes_of_string`; byte-oriented bounds and encoded conversions. | [NAT-806]; collect remaining width-specific loads/stores in [NAT-805]. |
| [Stdlib](../compiler/jscomp/stdlib/stdlib.cppo.ml), [Hashtbl](../compiler/jscomp/stdlib/hashtbl.cppo.ml), [String](../compiler/jscomp/stdlib/string.ml) | `%equal`, `%compare`, `caml_hash`, `caml_string_hash`; structural order, NaN/functions and stable hashes. | [NAT-807] plans runtime `caml_equal`, `caml_compare`, `caml_min`, `caml_max`; these are planned dispatch names, not claimed source externals. |
| [Array](../compiler/jscomp/stdlib/array.cppo.ml), [Int64](../compiler/jscomp/stdlib/int64.ml) | `caml_array_make`, `caml_array_sub`, `caml_array_append` (non-MELANGE branch), `caml_array_concat`, `caml_array_blit`, `%array_safe_get`, `%array_safe_set`; `%int64_add`, `%int64_lsr`, `caml_int64_float_of_bits`; signed-width operations. MELANGE Array append uses a JS send named concat and needs a Python branch. | [NAT-808] array and 64-bit runtime; [NAT-804] target forms; [NAT-805] reports exact calls. |
| [Stdlib](../compiler/jscomp/stdlib/stdlib.cppo.ml), Printf, Format, Std_exit | `caml_ml_open_descriptor_in`, `caml_ml_open_descriptor_out`, `caml_ml_output`, `caml_ml_output_bytes`, `caml_ml_output_char`, `caml_ml_flush`, `caml_ml_out_channels_list`; Python channels/output/flush and exit-time flushing. Full input/seek/Marshal APIs remain excluded. | [NAT-809]. |
| [Sys](../compiler/jscomp/stdlib/sys.cppo.ml), Stdlib | `%sys_argv` is the pin's argv primitive; `caml_sys_getenv`, `caml_sys_time`, `caml_sys_file_exists`, `caml_sys_executable_name`, `%backend_type`, `%word_size`, `%int_size`, `%big_endian`, `#os_type` supply selected system values; `Sys.opaque_identity` (`%opaque`) must remain in the bootstrap interface/implementation for CamlinternalLazy.force, alongside max_string_length and word_size; Stdlib has `caml_sys_exit`. Sys's mel.config/get_index and process external forms need Python replacements. | [NAT-809] plans runtime `caml_sys_argv`: explicitly lower/bridge `%sys_argv` to that entry rather than report it as a source external. [NAT-804] removes JS forms. |
| [Stdlib](../compiler/jscomp/stdlib/stdlib.cppo.ml), [Int64](../compiler/jscomp/stdlib/int64.ml), numeric/formatting modules | `caml_format_int`, `caml_format_float`, `caml_int_of_string`, `caml_float_of_string`, `caml_int64_format`, `caml_int64_of_string`; bases, separators, negative zero and hex floats. | [NAT-810]. |
| [CamlinternalAtomic](../compiler/jscomp/stdlib/camlinternalAtomic.ml), [Atomic](../compiler/jscomp/stdlib/atomic.cppo.ml), [Stdlib](../compiler/jscomp/stdlib/stdlib.cppo.ml), Seq | OCaml mutable v cells with `%eq`, `%addint`, `%ignore`; Stdlib’s non-MELANGE `#else` alternatives declare `%makemutable`, `%atomic_load`, `%atomic_cas`; under the audited `-D MELANGE` preprocessing these declarations and their at_exit uses are absent. The active MELANGE branch registers exit callbacks through an ordinary reference (`exit_function := new_exit`). Sequential make/get/set/exchange/identity-CAS/fetch-add only. No mel.config occurs in CamlinternalAtomic; no domain-token external occurs in Domain. | [NAT-812] compiles both Atomic units before Seq; [NAT-805] records surviving calls. No native atomic runtime family is assumed. |
| [CamlinternalLazy](../compiler/jscomp/stdlib/camlinternalLazy.ml), [Lazy](../compiler/jscomp/stdlib/lazy.ml), Seq | `%identity` casts, LAZY_DONE/VAL fields, Sys.opaque_identity (`%opaque`) and `%lazy_force` require Python representation/forcing support. mel.config/mel.as and uncurried forms occur in CamlinternalLazy, not CamlinternalAtomic. Remove Obj-based indirect; omit Lazy.Mutexed's native mutex/backtrace path. | [NAT-804] target forms; [NAT-812] sequential forcing implementation before Seq, preserving cached exceptions/Undefined; [NAT-805] reports primitives. |
| [Domain](../compiler/jscomp/stdlib/domain.ml), [Format](../compiler/jscomp/stdlib/format.ml), Hashtbl | DLS.new_key/get/set provide one lazily initialized value per key; set must override it. Ignore split_from_parent only because spawn is unsupported. Format registers Domain.at_exit callbacks in formatter initializers: forward registration to Stdlib.at_exit for process-exit flush. Its top-level Domain.before_first_spawn must accept registration at import without running the callback (no spawn will occur). Preserve Format's separate Stdlib.at_exit flush registration. self/main-domain queries return the single-domain identity; no Js.Promise initialization. | [NAT-813] implements stub before Hashtbl and [NAT-814] Format. [NAT-809] exit flushing; [NAT-805] verifies no native domain/token primitives are introduced. |
| [Printexc](../compiler/jscomp/stdlib/printexc.cppo.ml), [Fun](../compiler/jscomp/stdlib/fun.ml) | `caml_exn_slot_name`, `caml_exn_slot_id`, `caml_get_exception_raw_backtrace`, `%raise_with_backtrace` are pinned spellings. Bootstrap names/printers use Python exception values; raw-backtrace capture returns an empty opaque token, and raising preserves exception identity for Fun.protect. Compiled Printexc printers also format uncaught exceptions. Native trace-formatting APIs are removed. | [NAT-804] JS exception forms; [NAT-812] bootstrap replacement; [NAT-805] reports surviving calls. |
| [Random](../compiler/jscomp/stdlib/random.cppo.ml) | Math.random raw seed acquisition and Digest.string in State.full_init are real pinned dependencies. Replace the former with Python seed acquisition and the latter with private hashlib MD5 of the same OCaml byte sequence; preserve native seed mixing without importing the excluded Digest module. | [NAT-804] raw fragment; [NAT-813] seed-mixing replacement before Hashtbl. |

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

## NAT-811 collection build and stack audit

All ten collection units build with `dune build @stdlib-py/collections`,
including Python CMI and CMJ call metadata. Consumer package, golden and Cram
rules publish the labelled facades with their implementation dependencies.
The native-comparable `stdlib_collections` golden case checks all ten units.
No runtime primitive is missing for these units (see [the census](runtime-prims.md)).

Python-only `overrides/list.ml` preserves the pinned implementation except for
`init`: its accumulator loop calls `f` in ascending index order then reverses.
Generated `List.init`, `length_aux`, and `rev_append` contain self-tail loops;
`ListLabels.init/length/rev` reference these same functions. Both modules handle
100,000 elements with the default recursion limit and preserve negative/zero
length behavior. No recursion-limit change is used. The original tail-mod-cons
`init` helper shares its name with its exported wrapper; it raised
`RecursionError` before this override. Upstream JavaScript sources are unchanged.

The complete public List/ListLabels audit runs at CPython's default limit of
1,000 on both 3.12 and 3.14. Every public `val` in the pinned List signature
has a probe; a coverage assertion prevents silently omitting a function.
Each probe runs at 100 and 3,000 elements (per input list). Searches reach the
last element; absent membership queries, all-true `for_all`, all-false `exists`,
and equal lists force full scans. Physical association probes reuse the last
key object. Sequence probes consume their producers completely.

| List / ListLabels operation | Measured size/result | Stack behavior after NAT-819 |
| --- | --- | --- |
| `concat_map` | 100 and 3,000 singleton results succeed | NAT-819 dispatches the mutually recursive helpers without growing the stack. |
| `mem`, `memq`, `mem_assoc`, `mem_assq`, `for_all`, `for_all2`, `exists`, `exists2`, `equal` | Full scans of 100 and 3,000 succeed | NAT-819 preserves tail positions in Boolean right operands, enabling the self-tail loops. Early termination also completes on large lists. |
| `fold_right`, `fold_right2`, `combine`, `split`, `split_map`, `remove_assoc`, `remove_assq`, `flatten` / `concat` | 100 succeeds; 3,000 raises `RecursionError` | Linear non-tail depth. Flatten/concat count outer singleton lists; removals scan for an absent key. |
| `merge` | Interleaved lists of 100 each succeed; 3,000 each raise `RecursionError` | Linear in merged prefix. |
| All other public List operations listed below | 100 and 3,000 complete | This result covers the stated probe inputs and callbacks, not arbitrary callback stack use. |
| `init`, `length`, `rev` (additional large test) | 100,000 succeeds | Self-tail loops; init uses an extra reversed accumulator. |

The other measured List/ListLabels operations are:

`append`, `assoc`, `assoc_opt`, `assq`, `assq_opt`, `compare`, `compare_length_with`, `compare_lengths`, `cons`, `drop`, `drop_while`, `fast_sort`, `filter`, `filter_map`, `filter_mapi`, `filteri`, `find`, `find_all`, `find_index`, `find_map`, `find_mapi`, `find_opt`, `fold_left`, `fold_left2`, `fold_left_map`, `hd`, `init`, `is_empty`, `iter`, `iter2`, `iteri`, `length`, `map`, `map2`, `mapi`, `nth`, `nth_opt`, `of_seq`, `partition`, `partition_map`, `rev`, `rev_append`, `rev_map`, `rev_map2`, `singleton`, `sort`, `sort_uniq`, `stable_sort`, `take`, `take_while`, `tl`, `to_seq`.

List sorting uses logarithmic divide depth with looped internal merges, unlike
public `merge`. Both `compare` and `equal` complete full equal-list traversals
at 3,000 elements. The nine short-circuit scans listed in the table and the
mutually recursive `concat_map` also complete their 3,000-element probes after
NAT-819. Tail-mod-cons `map`, `mapi`, `map2`, filters, `take` and `take_while`
complete their probes too. These results cover the stated inputs and callbacks;
the non-tail operations listed in the table still consume linear stack depth.
The exact overflow threshold depends on caller frames; these measurements do
not assert a universal 1,000-element cutoff.

The remaining collection audit uses 3,000-element arrays, strings/bytes, buffer
contents, or sequences. The following explicit probe inventory (including the
labelled aliases) completes on both Python versions:

- **Array / ArrayLabels:** `init`, `copy`, `sub`, `fill`, `blit`, `append`, `concat`, `iter`, `iteri`, `iter2`, `map`, `mapi`, `map2`, `map_inplace`, `mapi_inplace`, `fold_left`, `fold_right`, `fold_left_map`, `equal`, `compare`, `exists`, `exists2`, `for_all`, `for_all2`, `mem`, `memq`, `find_opt`, `find_index`, `find_map`, `find_mapi`, `split`, `combine`, `sort`, `stable_sort`, `fast_sort`, `to_list`, `of_list`, `to_seq`, `to_seqi`, `of_seq`.
- **Bytes / BytesLabels and String / StringLabels:** `make`, `init`, `sub`, `cat`, `concat`, `iter`, `iteri`, `map`, `mapi`, `fold_left`, `fold_right`, `exists`, `for_all`, `trim`, `escaped`, `uppercase_ascii`, `lowercase_ascii`, `capitalize_ascii`, `uncapitalize_ascii`, `starts_with`, `ends_with`, `index`, `index_opt`, `index_from`, `index_from_opt`, `rindex`, `rindex_opt`, `rindex_from`, `rindex_from_opt`, `contains`, `contains_from`, `rcontains_from`, `split_on_char`, `compare`, `to_seq`, `to_seqi`, `of_seq`, `is_valid_utf_8`, `is_valid_utf_16be`, `is_valid_utf_16le`.
- **Buffer:** `create`, `length`, `contents`, `to_bytes`, `sub`, `blit`, `nth`, `add_char`, `add_string`, `add_bytes`, `add_substring`, `add_subbytes`, `add_buffer`, `add_substitute`, `to_seq`, `to_seqi`, `of_seq`, `add_seq`, `truncate`, `clear`, `reset`, `add_utf_8_uchar`, `add_utf_16be_uchar`, `add_utf_16le_uchar`.
- **Bytes / BytesLabels additionally:** `copy`, `to_string`, `of_string`, `fill`,
  `blit`, `blit_string`, `extend`, `sub_string`.

Array predicate/equality/membership probes traverse the full arrays. Text
searches scan to the far end or for an absent byte; prefix/suffix comparisons
cover the entire string; trim scans whitespace, escape processes backslashes,
and concat/split/sequence probes process 3,000 pieces/elements. Buffer UTF
encoders run 3,000 times on initially empty buffers, exercising their resize
retry; substitution processes 3,000 substitutions. Array stable sorting has
logarithmic divide depth. Each Buffer probe receives fresh 3,000-byte contents. Truncate checks a
3,000-to-1,500-byte change; clear and reset independently check a
3,000-to-zero change, with pre/post lengths and contents asserted. These
measurements do not claim that clear/reset perform linear work.
Additional 10,000-element result assertions verify every output value for
List map/filter/append/sort variants, Array sort/stable_sort/fast_sort and
both list conversion directions, plus exact text search indices and concat
contents. The Array stack probes also assert the complete sorted result.

These are the operations empirically covered by
[scripts/tests/test_compiled_collections.py](../scripts/tests/test_compiled_collections.py).
Unlisted APIs (including channel I/O, additional substring/edit-distance APIs,
and primitive-only externals inlined by the compiler), arbitrary user callbacks,
and recursively composed Seq producers have no stack-safety claim here.
StdLabels reexports the four labelled facades and inherits these same limits.
The tests preserve `sys.getrecursionlimit()`; no recursion-limit increase is used.

## NAT-813 containers and sequential execution

`dune build @stdlib-py/containers` publishes all nine units with their CMI,
Python and hidden CMJ artifacts. The native-comparable `stdlib_containers`
case covers polymorphic and functor hash tables, Map/Set functors, queues,
stacks, labelled facades, Random, Domain and Mutex.

Domain supports one main domain, sequential DLS (including reentrant initialization
and set-during-initialization), and process exit callbacks via Stdlib.at_exit.
Before-first-spawn registrations are accepted and never executed: spawning is
unsupported and absent from the public signature. Mutex tracks a boolean lock;
protect unlocks on success and exception, but offers no thread synchronization.
Atomic operations are sequential only, with no cross-thread memory ordering.
Random states and domain-local defaults are sequential and not thread safe;
entropy initialization is non-cryptographic.

The Python Random override ports OCaml 5.3.0 stdlib/random.ml and runtime/prng.c
L64X128 using int64 arrays instead of Bigarray, and a private MD5 helper instead
of Digest/In_channel. Copy, split and binary serialization are supported.
Native and Python sequences match exactly for equal representable seed values,
including empty, zero, [1;2;3], and [-1;-2147483648;2147483647]. Python int/min_int/
max_int retain the project's signed 32-bit contract; native 64-bit OCaml int
extrema are different values and cannot be supplied as Python OCaml ints.
Digest strings preserve raw bytes using ADR 0002 UTF-8/surrogateescape (not latin-1).
Functor-result dynamic calls and user callbacks use curry dispatch; statically
known compilation-unit calls use published Python arity metadata.

Stack probes at the unchanged default recursion limit cover 3,000 ascending
Map/Set inserts, cardinal and fold, Queue/Stack copy/length/fold, and constant-hash
Hashtbl.Make chains (100 and 3,000 entries, add/find/copy/length). These complete
on both tested Python versions; balanced tree depth is logarithmic. This is no
stack-safety claim for every container API, callback, or nested sequence producer.

NAT-813 Round 2: Hashtbl reads OCAMLRUNPARAM (CAMLRUNPARAM only when the former
is unset) once at import, matching native 5.3 String.contains params 'R' behavior.
An empty OCAMLRUNPARAM suppresses the fallback. JavaScript retains false.
Python Random exports state/top-level int_in_range, int32_in_range,
int64_in_range, nativebits, nativeint and nativeint_in_range. Nativeint is signed
32-bit: nativebits returns all low 32 draw bits, including the sign bit (it is
not restricted to 31 nonnegative bits). This matches OCaml 5.3 random.ml's
Nativeint.size=32 branch; bounded nativeint uses the native int32 algorithm.

## NAT-814 formatting verification

All 45 selected M5 units are compiled. `@stdlib-py/formatting` publishes
CamlinternalFormat, Printf and Format with matching CMI and Python CMJ metadata.
Native-comparable printf_basic and format_basic goldens cover conversions, custom
printers, channels, continuation printers, boxes and process-exit flushing.
Format uses the sequential Domain DLS implementation; native/concurrent domain
integration remains excluded. No new runtime primitives were needed.

NAT-814 review verification also covers encoded-byte default Format widths
(two-, three- and four-byte UTF-8 text), matching OCaml 5.3.0, and mandatory
compile sandboxes that isolate declared CMI inputs during parallel publication.

## M6 Belt

All eleven selected [Belt modules](../belt-py/README.md) compile and import:
Belt, Belt_List, Belt_Array, Belt_Option, Belt_Int, Belt_Float, Belt_Id,
Belt_Range, Belt_SortArray, Belt_SortArrayInt and Belt_SortArrayString.
The [runtime gap record](../belt-py/GAPS.md) describes host replacements and
limits. Options preserve the runtime NONE sentinel and nested Some boxes;
Array undefined/uninitialized reads use that representation. The
[belt_basic golden](../tests/golden/belt_basic/main.ml) exercises the dependency
closure, Id functors and deep Range traversal. The larger upstream collection
suite is assigned to NAT-825; other Belt families remain excluded.
