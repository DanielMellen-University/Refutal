# Silicon findings (RF-013)

Target: [DanielMellen-University/Silicon at `8a086280`](https://github.com/DanielMellen-University/Silicon/tree/8a086280e902f0850cf5536b324b686189d775d4), read-only inspection of the pinned source. The target was not built, changed, run, or given any commit, PR, or issue. Models, configs, and tests live in Refutal under `findings/specs/silicon/`.

## Invariants

From `src/kernel.rs` at the pin (`MAX_TASKS = 4`, slot 0 is the protected console task, workers use slots 1 to 3), the bounded Kani models check:

- Allocation stays within the four-slot limit, picks the first free worker slot, and fails only when every worker slot is live.
- Retirement (`cmd_kill`) clears only the requested live worker slot; the console slot and out-of-range ids are never retired.
- Round-robin selection (`task_switch`) always lands on a live slot and skips no eligible slot in scan order.

Each harness uses symbolic inputs (`kani::any()`) over the live-slot mask and, where relevant, the task id or current slot, with independent expected-value predicates.

## Checks and results

The [Refutal configuration](specs/silicon/refutal.toml) pins three Kani checks: `silicon-task-allocation` (unwind 8), `silicon-task-retirement` (unwind 1), and `silicon-task-selection` (unwind 8). Run with a preinstalled Kani:

```sh
python -m refutal list --config findings/specs/silicon/refutal.toml --json
python -m refutal run --config findings/specs/silicon/refutal.toml --allow-kani --strict --check silicon-task-allocation --check silicon-task-retirement
python -m refutal run --config findings/specs/silicon/refutal.toml --allow-kani --strict --check silicon-task-selection
```

The adapter allows at most two Kani models per invocation, so the three checks run as two plus one.

**Native verdict: not run.** Kani and Cargo were not installed in the verification environment, so the adapter returned skipped/not-run for every check. No property is reported as proved, no counterexample was produced, and no Silicon implementation bug was established. The recorded adapter evidence is in [preflight.json](specs/silicon/preflight.json). The JIT and reference interpreter were not run, so no JIT-versus-interpreter equivalence is claimed.

### Corroboration, not a formal result

Exhaustive Python mirrors of the three models run in CI (`tests/test_silicon_findings.py`): 8 allocation masks (plus allocate-retire-allocate reuse), 512 retirement mask/id pairs, and 20 selection mask/current pairs, each checked against independent expected values. These counts describe the mirrors, not a Kani run and not the kernel.

## Model versus Rust code

The models project only the live-slot mask arithmetic of `task_create`, `cmd_kill`, and `task_switch`. They do not model guest stacks, context switching, the assembler that emits the kernel, console parsing or output, scheduling timing, page tables, instruction decoding, or the JIT. A green Kani run would prove the bounded standalone models only; it would not prove Silicon.

No target bug was observed by these bounded checks. That is not a claim that Silicon is proved or bug-free.
