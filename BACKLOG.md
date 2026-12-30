# Refutal backlog

- **RF-001**: Repo scaffold, backlog, lint/test CI, and the configured CLI runner with bounded, replayable witnesses (done, #1).
- **RF-002**: Common repo adapter interface and opt-in target integration (done, #2).
- **RF-003**: Opt-in CBMC bounded C model checks and replayable counterexamples (done, #3).
- **RF-004**: Opt-in Kani bounded Rust proofs and concrete replay-test generation (done, #4).
- **RF-005**: Fuzzing adapter for functional properties and synthetic replay fixtures.
- **RF-006**: Opt-in TLC checks for reviewed finite TLA+ models and state-delta evidence (done, #5).
- **RF-007**: Plain-English step-by-step counterexample explainer (done, #9).
- **RF-008**: Opt-in advisory checks and a non-installed GitHub Actions template; operational errors remain nonzero (done, #6).
- **RF-009**: Terminal report and local read-only web dashboard.
- **RF-010**: Release v1.0.0 with examples, documentation and known limits.
- **RF-011**: Refutal real run on Relic with findings report (`findings/relic.md`) (done, #15).

- **RF-012**: Refutal real run on Bedrock with findings report (done, #10).

- **RF-013**: Refutal real run on Silicon with findings report (findings/silicon.md) (done, #17).
- **RF-014**: Refutal real run on Ballot with findings report (findings/ballot.md) (done, #16).
- **RF-015**: Refutal real run on MONOLITH with findings report (done, #14).

- **RF-016**: Findings overview across all Refutal targets (`findings/README.md`) (done, #18).

External adapters are opt-in and operate only on reviewed local models. Take one
ticket per PR, with explicit tests and an exact CI result. Keep proof claims
tied to the model, property, input and bound actually checked.
