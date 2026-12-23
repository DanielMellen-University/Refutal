# Refutal backlog

Each feature should have a small synthetic demonstration, focused tests and
clear terms for what it proves. Favor isolated adapters over project-specific
logic in the runner.

1. **Observed trace foundation.** Versioned manifest, explicit trace and
   deterministic first failure; standalone replay; local CLI and Linux/Windows
   tests. No external tool executes in this slice.
2. **Adapter contract.** Normalize result and counterexample events and
   distinguish test harness errors, unavailable engines, and genuine failed
   invariants. Accept only explicitly configured tool integrations. Bound
   time and output and keep runs opt-in.
3. **CBMC example.** Check a small standalone C invariant with an explicit
   unwind bound and explain what that bound does not cover.
4. **Kani example.** Check one Rust state-machine invariant with a replayable
   synthetic witness.
5. **TLA+ example.** Validate an explicit finite model and normalize its
   counterexample trace. State the model assumptions.
6. **Fuzzing adapter.** Accept trusted local fuzz targets for functional
   property tests and normalize minimized synthetic failures for replay.
7. **Project opt-ins.** Scope one well-defined invariant at a time with
   maintainers of Relic, Wiretap, Bedrock, Ballot, Silicon, MONOLITH and
   M0N0LITH-2. Keep each integration separate, with no unsolicited checkout,
   execution, or change to target repositories.
8. **Advisory PR evidence.** Emit annotations and preserve small approved
   replay fixtures. Verification findings warn by default; tool/setup errors
   and failing harness tests remain distinct.
9. **Read-only dashboard.** Display existing, approved report files and
   explain first failures step by step. Do not start a remote runner.
