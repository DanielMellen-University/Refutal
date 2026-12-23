# Refutal backlog

- **RF-001**: Repo scaffold, backlog, lint/test CI, and the configured CLI runner with bounded, replayable witnesses (done, #1).
- **RF-002**: Common repo adapter interface and opt-in target integration (done, #2).
- **RF-003**: CBMC bounded model checking adapter.
- **RF-004**: Kani bounded model checking adapter for Rust.
- **RF-005**: Fuzzing adapter for functional properties and synthetic replay fixtures.
- **RF-006**: TLA+ temporal logic adapter.
- **RF-007**: Plain-English step-by-step counterexample explainer.
- **RF-008**: Warn-only PR check mode and GitHub Actions workflow template.
- **RF-009**: Terminal report and local read-only web dashboard.
- **RF-010**: Release v1.0.0 with examples, documentation and known limits.

External adapters are intentionally not part of the first slice. Take one
ticket per PR, with explicit tests and an exact CI result. Keep proof claims
tied to the model, property, input and bound actually checked.
