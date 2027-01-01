# CBMC example (C)

Two standalone synthetic C models: `pass.c` satisfies its assertions
within the unwind bound, `fail.c` does not. The target label in
`refutal.toml` is only a label; no target checkout is used.

```sh
python -m refutal list --config examples/cbmc/refutal.toml
python -m refutal run --config examples/cbmc/refutal.toml --check sample-pass --allow-cbmc --strict
python -m refutal run --config examples/cbmc/refutal.toml --check sample-fail --allow-cbmc --strict --witness cbmc-witness.json
python -m refutal replay cbmc-witness.json
```

Needs a preinstalled CBMC 6.x. Without it the checks report
`skipped`, not a proof. Review a model before updating its pinned
SHA-256 in `refutal.toml`.
