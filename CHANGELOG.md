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
  witnesses, without rerunning a checker or target.
- A local, loopback-only dashboard over saved results and matched
  witnesses (`refutal serve`).
- Warn-only advisory reports (`--warn-only`) with optional GitHub
  Actions annotations and step summary.
