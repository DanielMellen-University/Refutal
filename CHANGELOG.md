# Changelog

All notable changes to Refutal are recorded here. The format follows
Keep a Changelog, and versions follow Semantic Versioning.

## [1.0.0]

First stable release. Refutal checks named invariants against recorded
states and pinned local models, and reports the first counterexample
with a replayable witness. A pass covers only the supplied trace,
model, bound and assumptions; it is not a proof about all executions.
