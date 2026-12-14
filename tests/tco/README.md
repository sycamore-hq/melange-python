<!-- SPDX-License-Identifier: MIT -->

# Tail-call regression tests

See [the user guarantees and limits](../../docs/tail-calls.md) for supported
tail positions and a checked accumulator rewrite. The doc verification test is
`scripts/tests/test_tail_calls_doc.py`. The self closure regression in
`positions/tailcall_inline_test.ml` also checks NAT-780 iteration isolation.


NAT-818 classifies grouped Lam at the entry to Python rendering, after shared
optimization and before Python lowering/self TCO. `Py_tco_groups.classify` returns
SCC records using `Lam_scc.scc_bindings ~python:true`, including the original binding nodes
and Ident identities. NAT-819 consumes these records to form dispatch loops; no second graph
analysis is performed. A source cycle optimized into self recursion
is intentionally classified according to its resulting Lam graph.

An eligible SCC contains at least two function bindings. Every reference from a
member's body to another member (including itself) must be a direct Lvar call
with exactly the callee's Lam arity in tail position. Arguments, conditions,
initializers, sequence prefixes, loop bodies, static-exit arguments, and try
bodies are non-tail. Branches, switch arms/defaults, let bodies, sequence suffixes,
Boolean right operands, static-catch bodies/handlers and exception handlers
inherit their surrounding tail position. Nested functions never inherit it.
A member value used within the SCC, including a nested closure capture, rejects
the SCC. Non-function SCCs and singletons are reported as ineligible.

Exports, external value references, external partial/overapplied calls and
references captured by other closures set `outside_direct_calls`. These external
uses do not reject a group: the next lowering pass must retain callable wrappers
or entrypoints for these members. A direct external full-arity call alone does
not set this value-use flag. Members with internal value uses are also flagged.

`MELPY_DEBUG_TCO=1` prints deterministic SCC reports to stderr only through the
Python renderer. The diagnostic flag itself does not change emission. The Cram regression checks the
pair, three-member cycle, non-tail rejection, export flags, repeatability,
unchanged Python output, silence by default, and unchanged/silent JS emission.
The Lam unit test exercises contexts and SCC partitioning without optimizer
simplification erasing the cases under test.

The Python-only SCC mode allocates an independent adjacency vector per vertex;
the default upstream JS SCC path is unchanged. Unit regressions assert exact
membership of two disjoint cycles plus a helper in one declaration and verify
that rejecting one cycle does not reject the other. Closure depth is measured
relative to each SCC's binding site. Local direct calls are not captures; calls
from a nested closure are. Partial/overapplied internal calls set the callee's
wrapper flag as well as rejecting the group. Non-function member initializers
are also scanned for value uses, even though they make the group ineligible.


NAT-819 dispatch execution coverage:

- `mutual.ml` runs two- and three-member cycles at 100,000 calls, mixed
  arities, self edges, Boolean branches, match arms, sequences, local lets,
  disjoint local SCCs with shadowing and outer captures, unit calls, argument
  permutations, higher-order wrappers, non-tail fallback, and closures with
  per-iteration parameters, locals, and mutable cells. Its identical native
  golden is `../golden/mutual_tail_calls/main.ml`.
- `dispatch_test.ml` constructs a zero/one-arity Lam cycle (zero arity is
  distinct from OCaml's one-argument unit function), including static-exit
  handlers and writes to a captured outer mutable binding.
- `../cram/mutual_dispatch.t` verifies original callable arities and profiles
  every iteration of a 100,000-call cycle: helper frame depth stays constant,
  and the Python recursion limit stays unchanged.

Each eligible SCC has one driver with a state index and the maximum number of
argument slots. A step returns the next index and padded argument tuple as one
value before the driver assigns any slots. Each member has a step helper to
allocate fresh parameter and local cells on every iteration; this also lets a
transition cross static-catch loops. Wrappers retain the original parameters
and `_arity` metadata for external callers. This uses a constant number of
Python frames, including when a saved closure starts another driver invocation.

`positions/control_paths.ml` also runs `handler_self_deep` and
`handler_mutual_deep`: self and mutual tail calls from `with` handlers complete
100,000 transitions per invocation at the default Python recursion limit.
The protected-body cases in that fixture separately require ordinary calls.
