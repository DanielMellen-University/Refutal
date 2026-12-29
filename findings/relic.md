# Relic bounded runtime findings

Target: [Relic `2c82070d294022c2e77a7d35751849166bd7e568`](https://github.com/DanielMellen-University/Relic/tree/2c82070d294022c2e77a7d35751849166bd7e568).
The target checkout was read-only for this task: nothing was committed,
pushed, or opened in Relic. All specs, harnesses, and this report live in
Refutal, under `findings/specs/relic/`. The
[runtime manifest](specs/relic/runtime.json) records the exact source blob
identities for the nine reviewed `runtime/c/` files.

Scope is deterministic integer arithmetic in the C runtime. Fixture inputs
are authored for this report; no program input came from a user, a network,
or a malformed-input campaign. List and string indexing, parser behaviour
on malformed input, and compiled-C versus bytecode-VM agreement were not
modelled in this run.
