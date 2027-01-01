# Queue trace example

The smallest end-to-end demo, Python only. `safe.json` stays within
capacity; `violation.json` exceeds it at step 2.

```sh
python -m refutal check examples/queue/safe.json --strict --json
python -m refutal check examples/queue/violation.json --strict --json --witness queue-witness.json
python -m refutal replay queue-witness.json
python -m refutal explain queue-witness.json --stdout-only
```

The repository-root `refutal.toml` runs the same two cases as a
configured suite: `python -m refutal run --json`.
