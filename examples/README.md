# Examples

Every example is synthetic and local. None of them check out, build
or run a target repository, and the native checkers stay off until
you pass their explicit opt-in flag.

| Directory | Shows | Needs |
| --- | --- | --- |
| `queue/` | Trace checks, a counterexample and replay | Python only |
| `cbmc/` | Bounded C model checking, pass and fail | CBMC 6.x, `--allow-cbmc` |
| `kani/` | Bounded Rust proofs, pass and fail | Kani, `--allow-kani` |
| `tla/` | Finite TLA+ model checking, pass and fail | Java and TLC, `--allow-tlc` |
| `fuzz/` | Reviewed fuzz harnesses and crash replay | `--allow-fuzz` |

List any suite without running it:

```sh
python -m refutal list --config examples/cbmc/refutal.toml
```
