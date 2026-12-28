# Relic bounded runtime findings

Target: [Relic `2c82070d294022c2e77a7d35751849166bd7e568`](https://github.com/DanielMellen-University/Relic/tree/2c82070d294022c2e77a7d35751849166bd7e568).
Refutal base: `82bdfee0d9ccdb96136f947b3dcfb79d6570ee88`.

This report is limited to deterministic integer arithmetic and valid list
indexing in the C runtime. Fixture inputs are authored for this report.
No program input came from a user, a network, or a malformed-input
campaign. Relic was read only; this change lives entirely in Refutal.
The [runtime manifest](specs/relic/runtime.json) records the exact source
blob identities. Model-checker and native-fixture results are separate:
an exhaustive check of a standalone model would not prove the full runtime.
