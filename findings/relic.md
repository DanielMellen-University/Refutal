# Relic bounded runtime findings

Target: [Relic `2c82070d294022c2e77a7d35751849166bd7e568`](https://github.com/DanielMellen-University/Relic/tree/2c82070d294022c2e77a7d35751849166bd7e568).
The target checkout was read-only for this task: nothing was committed,
pushed, or opened in Relic. All specs, harnesses, and this report live in
Refutal, under `findings/specs/relic/`. The
[runtime manifest](specs/relic/runtime.json) records the exact source blob
identities for the nine reviewed `runtime/c/` files.

Scope is deterministic integer arithmetic in the C runtime. Fixture inputs
are authored for this report; no program input came from a user, a network,
or a malformed-input campaign. List and string indexing, parser behaviour
on malformed input, and compiled-C versus bytecode-VM agreement were not
modelled in this run.

## Invariants

| Invariant | Adapter and bound | Result on this run |
| --- | --- | --- |
| **Addition overflow.** `add_ovf` reports overflow instead of wrapping when the sum leaves the `long long` range, and leaves the output untouched on overflow. | CBMC, unwind 8, 30 second timeout, overflow and assertion checks | **Not run:** CBMC is not installed on this machine. Native fixture examples passed (see below). |
| **Subtraction overflow.** `sub_ovf` reports overflow instead of wrapping when the difference leaves the `long long` range, and leaves the output untouched on overflow. | CBMC, unwind 8, 30 second timeout, overflow and assertion checks | **Not run:** CBMC is not installed on this machine. Native fixture examples passed (see below). |
| **Multiplication overflow.** `mul_ovf` reports overflow instead of wrapping, including the `LLONG_MIN * -1` corner, and leaves the output untouched on overflow. | CBMC, unwind 8, 30 second timeout, overflow and assertion checks | **Not run:** CBMC is not installed on this machine. Native fixture examples passed (see below). |

The three helpers in [the model](specs/relic/integer_model.c) are copied
verbatim from `runtime/c/rl_ops.c` at the pinned Relic commit (lines
19-38); see [RELIC-LICENSE.txt](specs/relic/RELIC-LICENSE.txt). The
model's default entry point is a symbolic CBMC harness: each helper is
called with nondeterministic `long long` operands and checked against
an independent overflow predicate (operand magnitudes against the
result limit for the result sign, in unsigned arithmetic that never
wraps, so the configured unsigned-overflow check cannot flag the
predicates themselves), asserting that overflow is reported
with the output untouched and that in-range results are exact. The
authored example tables (ordinary cases, both range endpoints, one
step past each endpoint) exist only behind
`-DREFUTAL_NATIVE_FIXTURE=1`, for the native fixture build.

## What actually ran

Refutal 0.1.0 on Python 3.12.3 parsed the configuration and listed the
single `relic-integer-guards` check. Running it with `--allow-cbmc`
returned `outcome: skipped`, `scope: not_run`, with the reason that the
`cbmc` tool is missing, so there is no CBMC proof and no counterexample
from this run. A skip is not a pass.

Separately, the standalone model was compiled natively with GCC 13.3.0
(`-std=c11 -Wall -Wextra -DREFUTAL_NATIVE_FIXTURE=1`) and executed;
all authored fixture examples passed, including the overflow cases
asserting the output value is left unchanged and that the independent
predicates agree with the tables. That is a native fixture result only. Model-checker and
native-fixture results are separate: an exhaustive check of a standalone
model would not prove the full runtime, and neither would these examples.
No counterexample was found, so there is nothing to replay. No bug in
Relic is claimed by this report.

## What the model does and does not cover

- The model covers the three overflow helpers in isolation. It says
  nothing about how callers in `rl_ops.c` turn a reported overflow into
  the Relic `int overflow` error, and nothing about the rest of the
  runtime: lists, strings, the host interface, graphics, processes, or
  UDP.
- The symbolic harness has no loops, so a CBMC run would cover every
  operand pair subject to the configured 30 second timeout; the
  configured unwind of 8 has nothing to unwind. That run has not
  happened: CBMC is not installed here, so there is no proof, only the
  native fixture examples. Values between the examples are not
  exercised natively.
- The pinned SHA-256 in `refutal.toml` is over the LF form of the model.
  Reading a model accepts exact-byte pin matches first, then falls back
  to CRLF-normalized bytes, so a Windows checkout with CRLF endings
  still matches the LF pin instead of failing as if the source had
  changed, and a pin recorded over CRLF bytes stays valid.

## Reproduce

From the Refutal checkout, listing and the default run are safe without a
solver; the third command requires explicit opt-in and only invokes a
matching preinstalled CBMC:

```sh
python -m refutal list --config findings/specs/relic/refutal.toml --json
python -m refutal run --config findings/specs/relic/refutal.toml --strict --json
python -m refutal run --config findings/specs/relic/refutal.toml --allow-cbmc --strict --json
```

Inspect the JSON outcome, scope, and reason; a timeout, missing
dependency, or inadequate bound is not evidence of correctness. The
native fixture check also runs in CI as
`tests/test_findings_relic.py` when a C compiler is available.

Part of the [findings overview](README.md) across all five targets.
