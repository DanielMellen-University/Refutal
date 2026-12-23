# Refutal

Refutal runs named invariants against recorded states and reports the first
counterexample in each trace. The built-in adapter needs Python 3.10+ and no
runtime packages. It checks what the trace contains; a pass is **not** a proof
about all executions.

From the repository root:

```sh
python -m refutal check examples/queue/safe.json --strict
python -m refutal check examples/queue/violation.json --witness queue-witness.json
python -m refutal replay queue-witness.json
```

The second command reports that the queue exceeds capacity at step 2. The
witness includes steps 0–2, the rules and the recorded failure. Replay
evaluates it again without reading the original files. It does not rerun a
target application.

## Manifest v1

The manifest is UTF-8 JSON with `version: 1` and an ordered `cases` array.
Each trace case has a unique `name`, `adapter: "trace"`, a relative `trace`
path rooted beside the manifest, and ordered `checks`. The trace is a
nonempty JSON array of state objects in observed order. A check names one
top-level `field`, a unique `name`, and a `rule`:

| Rule | Condition |
| --- | --- |
| `present` | The field exists; null counts as present. |
| `equals` | The value equals the check's `expected` JSON value, ignoring object key order but keeping JSON types distinct. |
| `integer_range` | The field is an integer in inclusive bounds `minimum` and `maximum`. |
| `nondecreasing` | The field is an integer that does not decrease across adjacent steps. |

The first failing step wins, with manifest check order breaking ties. A
case can add `skip` with a reason. Planned adapters `cbmc`, `kani`, `tla`,
and `fuzz` accept a case name but report **unavailable** and never execute a
tool. Invalid input reports **error**, not **fail**. Inputs are capped at
8 MiB per JSON document, 10,000 states per trace, 256 cases per manifest,
64 invariants per case, and 100 digits per integer. No arbitrary code,
network fetches or other repository access occur.

Use `--json` on either command for a versioned structured report. `check`
returns 0 for a completed run, including a non-blocking violation, 1 for a
violation with `--strict`, and 2 for invalid inputs or execution errors.
A successful `replay` returns 0 even though it reproduced a failure. An
inconsistent witness returns 2. `--witness` writes only the first failing
case to a new file and will not overwrite an existing file. A witness may
contain state data, so share only fixtures you are authorized to disclose.

## Development

```sh
python -m unittest discover -s tests -v
```

See [BACKLOG.md](BACKLOG.md) for staged work. License: [MIT](LICENSE).
