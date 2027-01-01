# Changelog

All notable changes to Refutal are recorded here. The format follows
Keep a Changelog, and versions follow Semantic Versioning.

## [1.0.0]

First stable release. Refutal checks named invariants against recorded
states and pinned local models, and reports the first counterexample
with a replayable witness. A pass covers only the supplied trace,
model, bound and assumptions; it is not a proof about all executions.

### Added

- Trace checks from `refutal.toml` suites and direct JSON manifests,
  with `present`, `equals`, `integer_range` and `nondecreasing` rules.
- Versioned JSON results with `proved`, `counterexample`, `error` and
  `skipped` outcomes, plus saved witness files for the first failure.
- Opt-in native checkers for pinned local models: CBMC for C
  (`--allow-cbmc`), Kani for Rust (`--allow-kani`), TLC for TLA+
  (`--allow-tlc`) and fuzzing for reviewed harnesses (`--allow-fuzz`).
  Missing tools report `skipped`, never a proof.
- Counterexample replay and offline explanation of saved results and
  witnesses. Trace and captured checker witnesses replay offline,
  without rerunning a checker or the target repository; fuzz replay
  instead rebuilds the saved harness and reruns the saved input, and
  succeeds only when the same failure kind happens again.
- A local, loopback-only dashboard over saved results and matched
  witnesses (`refutal serve`).
- Warn-only advisory reports (`--warn-only`) with optional GitHub
  Actions annotations and step summary.
- Local repository adapters for curated targets, gated on a reviewed
  source pin, running fixed argument vectors in disposable scratch.
- Bounded findings reports for Relic, Bedrock, Silicon, Ballot and
  MONOLITH under `findings/`, with no proof or target bug claimed
  where native checkers were not run.
- Synthetic examples for the queue trace, CBMC, Kani, TLC and fuzz
  adapters under `examples/`.

### Notes

- Native checker results depend on locally installed tools. Where a
  checker was not run, Refutal reports `skipped` and the findings
  reports claim no proof and no target bug.
- The dashboard serves saved evidence only. It binds to loopback,
  makes no external network calls, and never reruns a checker.
