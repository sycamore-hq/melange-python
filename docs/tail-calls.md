<!-- SPDX-License-Identifier: MIT -->

# Tail calls on Python

With `--target python`, the backend converts the direct tail calls below to
loops. A tail call returns the callee's result without further work in the
caller. These guarantees apply to the grouped Lam after shared optimization;
inlining can remove a call or turn a source mutual cycle into self recursion.
They do not promise constant memory for accumulated lists or saved closures.

## Guaranteed loop conversions

| Case | Behavior and executable evidence |
| --- | --- |
| Self tail calls | A single-function `let rec` becomes a loop for direct calls with the function's full arity. [List length](../tests/tco/positions/test_simple_tailcall.ml) runs through 100,001 cells. |
| Parameter swaps and dependent arguments | All new arguments are evaluated before parameters are assigned, preserving swaps and dependencies on old values. [Argument order tests](../tests/tco/positions/test_order_tailcall.ml) run 100,001 iterations. |
| Loop-body closure capture isolation (NAT-780) | Fresh cells preserve each iteration's parameters, locals and mutable references when closures escape. [Self closure and local accumulator tests](../tests/tco/positions/tailcall_inline_test.ml) and [mutual closure tests](../tests/tco/mutual.ml) retain distinct captured values. |
| Local `let rec` accumulators | Local functions receive the same self-call conversion. [Local accumulator](../tests/tco/positions/tailcall_inline_test.ml) runs 100,000 calls. |
| Mutual tail calls in one `let rec` | Two-function and three-function cycles use a shared dispatch loop. [Mutual execution tests](../tests/tco/mutual.ml) run 100,000 calls. |
| Mixed-arity cycles | Each transition carries a state and argument slots padded to the group's maximum arity with Python `None`; unused slots are not source arguments. [Three-arity cycle](../tests/tco/mutual.ml) and [zero/one-arity Lam test](../tests/tco/dispatch_test.ml) exercise this. |
| Disjoint SCCs | Each strongly connected component (SCC) is checked independently. An eligible cycle still lowers when a sibling SCC in the same `let rec` is ineligible. [Classifier partition tests](../tests/tco/groups_test.ml) and [local mixed cycles](../tests/tco/mutual.ml) cover this. |
| Self-edges inside a mutual SCC | The dispatcher also handles a member calling itself. [The `g` self-edge](../tests/tco/mutual.ml) exercises this. |
| Callable wrappers preserving original arity | Exported functions and functions passed to higher-order code retain callable entry points and their original parameters and `_arity` metadata. [Higher-order calls](../tests/tco/mutual.ml) exercise wrappers. |
| Reserved `_mel_py_tco_*` helper namespace | Generated dispatchers, steps, state and argument slots use reserved names. Raw Python must not define names in this namespace. [Raw-name regression](../tests/tco/raw_names.ml) checks that ordinary `_tco_*` globals remain visible inside steps. |
| Boolean tail positions | The right operand of `&&` or `||` inherits tail position for self and mutual recursion. Short-circuiting skips it whenever the left operand decides the result. [Boolean tests](../tests/tco/positions/and_or_tailcall_test.ml) check deep calls and observable stop branches. |
| Match branches and static exit handlers | Tail-position match arms, including guarded patterns and or-patterns lowered through `Lstaticcatch`/`Lstaticraise`, retain tail conversion. [Control paths](../tests/tco/positions/control_paths.ml) and [static-exit dispatch](../tests/tco/dispatch_test.ml) cover both recursion forms. Static-raise arguments themselves are non-tail. |
| Sequence, `if`/`else`, and local `let` bodies | The last expression after `;`, both conditional branches, and the body after `in` inherit surrounding tail position. [Mutual branches](../tests/tco/mutual.ml), [self argument/branch tests](../tests/tco/positions/test_order_tailcall.ml), and [Lam context tests](../tests/tco/groups_test.ml) cover these paths. |

## Limits

Unknown, indirect and higher-order calls (for example calling a parameter or a
function stored in a value) are ordinary calls unless shared optimization first
exposes a supported direct call. A wrapper can enter an optimized cycle, but
this does not make an arbitrary higher-order chain constant-stack.
Calls between compilation units are ordinary calls. Python cross-module
inlining is disabled in the selected configuration; see [module builds](modules.md).

Calls inside the protected body of `try ... with` remain ordinary calls so the
caller's exception handler frame stays active. A tail call in the `with`
handler branch can be converted if it inherits tail position. The Python IR
pass permits handler conversion only without a `finally` suite. OCaml
`try ... with` emits no such suite. [Protected-call tests](../tests/tco/positions/control_paths.ml)
check the body restriction. The same fixture
[checks handler tail calls](../tests/tco/positions/control_paths.ml) with
`handler_self_deep` and `handler_mutual_deep`: self recursion and both entry
points of a mutual cycle each run 100,000 handler transitions at the default
recursion limit. [Classification](../compiler/jscomp/core/py_tco_groups.ml)
and [rewriting](../compiler/jscomp/core/py_pass_tco.ml) define the handler rule.

Non-tail calls such as `1 + f (n - 1)`, the left operand of `&&`/`||`, a
condition, a `let` right-hand side, or a sequence prefix are not converted.
Neither are calls in arguments, loop bodies or nested function bodies treated
as tail edges of the enclosing function. A self-recursive function may have
both converted tail edges and ordinary non-tail edges. A mutual SCC requires
**every internal reference** to be a direct, full-arity tail call. Internal
partial or over-applied calls (arity mismatch), member values used as values,
or member references captured by nested closures disqualify that SCC.
External value uses and external partial/over-applied calls do not disqualify
it because wrappers preserve those uses. [Classifier tests](../tests/tco/groups_test.ml)
exercise these distinctions.

Non-function members disqualify a mutual SCC. This does not imply support for
arbitrary recursive values: [lowering](../compiler/jscomp/core/lam_compile_python.ml)
rejects general non-function recursive bindings, with a special path for the
lazy-value block representation. Singletons are ineligible for mutual dispatch
and are handled separately by self TCO.

Ordinary recursion uses Python's unchanged default frame limit. Exhaustion is
`Stack_overflow` when caught in OCaml. At a generated program entry point,
uncaught exhaustion prints `Fatal error: exception Stack_overflow` and exits
with status 2. An embedding Python host instead receives `RecursionError`;
imports do not replace its exception hook. [Overflow tests](../tests/tco/overflow/main.ml),
[uncaught entry](../tests/tco/overflow/uncaught.ml), and the
[process checker](../tests/tco/overflow/check.py) verify these behaviors and that
`sys.getrecursionlimit()` never changes. `make check-no-recursion-limit` enforces
the source restriction using the [guard](../scripts/check-no-recursion-limit.py).

For inspection, prefix a compiler invocation with `MELPY_DEBUG_TCO=1` and pass
`--target python`. SCC diagnostics on stderr list members, arities, eligibility
or rejection reasons, and wrapper needs. They do not change generated output
and are inactive on the JavaScript target. A singleton diagnostic is not a
failure of self TCO. See the [test guide](../tests/tco/README.md).

## Rewrite a function that reaches the frame limit

Before: each addition waits for a recursive result, retaining a Python frame.
This works for small inputs and raises `Stack_overflow` for a sufficiently large
input under the default limit.

<!-- example: before -->
```ocaml
let rec sum n = if n = 0 then 0 else n + sum (n - 1)
```

After: carry the pending sum in an accumulator; the recursive call is the
result of its branch. The local loop runs 100,000 calls at constant stack.

<!-- example: after -->
```ocaml
let sum_tail n =
  let rec loop n acc =
    if n = 0 then acc else loop (n - 1) (acc + n)
  in loop n 0
```

Both compute `55` for input `10`. At `100000`, the tail version returns
`705082704` because OCaml `int` arithmetic wraps at signed 32 bits on this
backend. The [documentation test](../scripts/tests/test_tail_calls_doc.py)
compiles these exact blocks and checks shallow results, caught exhaustion,
constant frame depth, and the unchanged recursion limit.

For lists, do not assume `List.init` solves a stack problem: the pinned
[List implementation](../compiler/jscomp/stdlib/list.ml) uses a constructor after
a recursive call, with `[@tail_mod_cons]`. Python's TCO pass does not implement
tail-modulo-constructor conversion. Use a tail-recursive builder with an
accumulator (as in [the list-length fixture](../tests/tco/positions/test_simple_tailcall.ml))
and reverse if order matters. Callbacks can also consume stack independently.
For mutual recursion, put the cycle in one `let rec ... and ...` declaration
and keep every internal edge direct, full-arity and tail-position; the
[even/odd example](../tests/tco/mutual.ml) runs at 100,000 calls without growing
the Python stack.
