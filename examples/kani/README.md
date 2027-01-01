# Kani example (Rust)

One standalone synthetic Rust model, `sample.rs`, with a passing and
an intentionally failing `#[kani::proof]` harness. The target label
in `refutal.toml` is only a label; no target checkout is used.

```sh
python -m refutal list --config examples/kani/refutal.toml
python -m refutal run --config examples/kani/refutal.toml --allow-kani --strict --witness kani-witness.json
python -m refutal replay kani-witness.json --rust-test replay.rs
```

Needs a preinstalled Kani release. Without it the check reports
`skipped`, not a proof. A completed proof covers only this reviewed
model, its assumptions and the unwind bound.
