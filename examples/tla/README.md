# TLC example (TLA+)

A finite counter model, `Counter.tla`, with a safe configuration
(`Safe.cfg`) and an unsafe one (`Unsafe.cfg`). Both are pinned by
SHA-256 in `refutal.toml`.

```sh
python -m refutal list --config examples/tla/refutal.toml
python -m refutal run --config examples/tla/refutal.toml --check sample-pass --allow-tlc --strict
python -m refutal run --config examples/tla/refutal.toml --check sample-fail --allow-tlc --strict --witness tlc-witness.json
python -m refutal replay tlc-witness.json
```

Needs a trusted Java runtime and a reviewed TLC jar, configured
through `REFUTAL_TLC_JAR` and `REFUTAL_TLC_JAR_SHA256`. Without them
the checks report `skipped`, not a proof.
