<!-- SPDX-License-Identifier: MIT -->

NAT-818 classifies grouped Lam at the entry to Python rendering, after shared
optimization and before Python lowering/self TCO. `Py_tco_groups.classify` returns
SCC records using `Lam_scc.scc_bindings ~python:true`, including the original binding nodes
and Ident identities. NAT-819 should consume these records at this call site;
no second graph analysis is needed. A source cycle optimized into self recursion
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
Python renderer. It performs no transformation. The Cram regression checks the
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
