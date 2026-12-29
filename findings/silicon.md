# Silicon findings (RF-013)

Target: [DanielMellen-University/Silicon at `8a086280`](https://github.com/DanielMellen-University/Silicon/tree/8a086280e902f0850cf5536b324b686189d775d4), read-only inspection of the pinned source. The target was not built, changed, run, or given any commit, PR, or issue. Models, configs, and tests live in Refutal under `findings/specs/silicon/`.

## Invariants

From `src/kernel.rs` at the pin (`MAX_TASKS = 4`, slot 0 is the protected console task, workers use slots 1 to 3), the bounded Kani models check:

- Allocation stays within the four-slot limit, picks the first free worker slot, and fails only when every worker slot is live.
- Retirement (`cmd_kill`) clears only the requested live worker slot; the console slot and out-of-range ids are never retired.
- Round-robin selection (`task_switch`) always lands on a live slot and skips no eligible slot in scan order.

Each harness uses symbolic inputs (`kani::any()`) over the live-slot mask and, where relevant, the task id or current slot, with independent expected-value predicates.
