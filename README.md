# Refutal

Refutal runs named invariants against recorded states and reports the first
counterexample in each trace. It needs Python 3.11+ and no runtime packages.
It checks what the trace contains; a pass is **not** a proof about all
executions.

From the repository root:

```sh
python -m refutal list
python -m refutal run --output results.json --witness queue-witness.json
python -m refutal report results.json
python -m refutal explain results.json --check queue-counterexample
python -m refutal replay queue-witness.json
```

The sample runs only synthetic local traces. The queue exceeds capacity at
step 2 in the second check. Its witness includes steps 0–2, the rules and the
recorded failure. Replay evaluates it again without the original files.
It does not rerun a target application.

Install with `python -m pip install .` to use `refutal` instead of
`python -m refutal`. Run from the repository root for the demo files.
Use `--config path/to/refutal.toml` to point at another suite.

## Configuration and results

A `refutal.toml` has `version = 1`, one or more `[[targets]]` tables with
a local name and `repo = "owner/name"`, and `[[checks]]` tables referencing
those target names. The `trace` adapter takes a local relative JSON path
and `[[checks.rules]]` tables. Run selected checks with repeatable
`--check NAME` flags. Target repository names are labels, not checkout
instructions. The TOML input and its normalized JSON representation are
both bounded to 8 MiB. Rule values (including nested ones) must be
JSON-compatible, with at most 100 digits per integer.

`run --json` prints a versioned result object; `--output` saves the same
object to a new file. Each result has the check name, target, outcome,
duration in milliseconds and tool versions. Outcomes are `proved`
(the supplied trace satisfies the rules, with `scope: "observed_trace"`),
`counterexample`, `error` and `skipped` (which includes unavailable
adapters with a reason). A violation warns without blocking by default;
`--strict` returns 1 for a counterexample. Invalid inputs and check errors
return 2. Explicit skips and unavailable adapters do not turn a result
into a proof.

`report` groups saved results by target. `explain` reports the first
violation from a saved result or a replay witness. Only the first failing
check is written to `--witness`; neither output flag overwrites files.
If a generated witness is too large for the replay reader, it isn't saved.

## Trace and direct JSON manifest v1

The lower-level `check` command also accepts a direct UTF-8 JSON manifest with `version: 1` and an ordered `cases` array.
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
