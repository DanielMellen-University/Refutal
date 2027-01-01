# Fuzz example

Reviewed synthetic harnesses in Python, C and Rust. The Python pair
needs no compiler: `safe.py` never crashes, `crash.py` fails on a
known input shape.

```sh
python -m refutal list --config examples/fuzz/refutal.toml
python -m refutal run --config examples/fuzz/refutal.toml --check python-crash --allow-fuzz --strict --witness fuzz-witness.json
python -m refutal replay fuzz-witness.json
```

Fuzz replay rebuilds the stored harness and reruns the minimized
input; it succeeds only when the same failure kind happens again.
Finding no crash in a campaign is reported with scope
`fuzz_campaign` and is not a proof.
