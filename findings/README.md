# Refutal findings overview (RF-016)

One overview of the five bounded target reports from RF-011 to RF-015:
Relic, Bedrock, Silicon, Ballot, and MONOLITH. Each target was inspected
read-only at a pinned commit, and every spec, harness, and report lives in
this repo under `findings/`. Numbers in this overview are copied from the
per-target reports, which stay the source of truth for their own run.

| Target | Ticket | Invariants checked | Adapter | Result | Report |
| --- | --- | --- | --- | --- | --- |
| [Relic](relic.md) | RF-011 | Integer overflow guards: `add_ovf`, `sub_ovf`, and `mul_ovf` report overflow instead of wrapping and leave the output untouched | CBMC, unwind 8, 30 second timeout | Not run: CBMC not installed; native fixture examples passed | [relic.md](relic.md) |
| [Bedrock](bedrock.md) | RF-012 | WAL recovery redo/undo ordering and MVCC page selection with snapshot retention | Kani 0.69.0, unwind 8, 90 seconds per harness | Not run: matching preinstalled Linux Kani absent; repo adapter skipped without Cargo/rustc | [bedrock.md](bedrock.md) |
| [Silicon](silicon.md) | RF-013 | Four-slot task allocation first-free and reuse, retirement protecting the console slot, round-robin selection staying live (live-current precondition: current slot must be live) | Kani, three checks, unwind 8/1/8 | Not run: Kani and Cargo not installed; exhaustive mirrors in CI | [silicon.md](silicon.md) |
| [Ballot](ballot.md) | RF-014 | At most one leader per term, one vote per voter per term, leader holds a majority, terms never go backwards, log-freshness vote gate | TLC, three profiles: 1, 3, and 5 nodes, terms to 2 | Not run: no Java and no pinned TLC jar; exhaustive mirrors in CI | [ballot.md](ballot.md) |
| [MONOLITH](monolith.md) | RF-015 | Window focus single stored focus with topmost non-minimized survivor handoff, document byte and line budgets (16 MiB, 65,536 lines) | TLC, three checks, 30-second budget each | Not run: no trusted TLC jar and SHA-256 pin configured; Python mirrors in CI; standalone C fixture passed 23 assertions separately with GCC 14.2.0, not in CI | [monolith.md](monolith.md) |

## Summary

In plain English: Refutal formally proved nothing in these five runs, and
it found no bug and no counterexample in any target. In every run the
native checker was not installed or not configured, so every configured
check returned skipped or not-run, and a skip is not a pass. What did run
was corroboration only: exhaustive Python mirrors of the bounded models,
native fixture examples, and adapter preflights, all recorded in the
per-target reports. No target is claimed proved or bug-free.

## How to read these results

- **Proved within bounds** would mean the native checker ran and the
  bounded model held for every input inside the stated bound. No target
  report claims this.
- **Counterexample found** would mean the checker produced a replayable
  witness. None was produced.
- **Not run** means the checker was missing or unconfigured and the
  adapter returned skipped/not-run. It is evidence about the environment,
  not about the target.
- **Corroboration** means a Python mirror, native fixture, or preflight
  exercised the model outside the checker. It supports the model, and it
  is not a formal result and not a run of the target implementation.

## Why each native check did not run

| Target | Missing piece |
| --- | --- |
| Relic | CBMC is not installed on the verification machine |
| Bedrock | Matching preinstalled Linux Kani absent; Cargo and rustc absent for the repo adapter |
| Silicon | Kani and Cargo not installed in the verification environment |
| Ballot | No Java, no `REFUTAL_TLC_JAR` pin, no trusted TLC jar installed or configured |
| MONOLITH | No trusted TLC jar and SHA-256 pin configured; CBMC not on PATH and not accepted for MONOLITH C++ in this revision |

## Corroboration counts

Counts below describe mirrors and fixtures, copied exactly from the
per-target reports. They are not checker runs.

- Relic: the standalone model compiled natively with GCC 13.3.0 and all
  authored fixture examples passed, including overflow cases asserting the
  output is left unchanged. Values between the examples were not exercised
  natively.
- Bedrock: no mirror count is claimed. Refutal 0.1.0 on Python 3.12.16
  parsed the configuration and both check groups returned
  `scope: not_run`; the repo adapter preflight pinned 61 files and
  965,491 bytes and skipped without build or test stages.

- Silicon: exhaustive Python mirrors checked 8 allocation masks (plus
  allocate-retire-allocate reuse restoring the exact original mask and
  reusing that same slot), 512 retirement mask/id pairs, and 20 selection
  mask/current pairs under the live-current precondition.
- Ballot: the exhaustive Python mirror explored 1,180 states and 2,330
  edges for the three-node profile, 3,534 states with equal log ranks, and
  5 states for one node. The five-node mirror explored 783,305 states and
  2,868,555 edges in the same CI test.

- MONOLITH: the Python focus mirror exercised 3 reachable states and 6
  operation edges with one window ID, and 55 states and 366 operation
  edges with three window IDs. The arithmetic mirror checked all 405 guard
  probes, and the standalone C fixture passed 23 assertions separately
  with GCC 14.2.0 (not in CI; only the Python mirrors run in CI), including exact caps and representative `size_t` extremes.

## Real bugs found

None. No target report establishes an implementation bug, and no
counterexample exists to replay. Each report says so in its own words:
[Relic](relic.md) claims no bug, [Bedrock](bedrock.md) has no
counterexample, proof, or native test result, [Silicon](silicon.md) and
[Ballot](ballot.md) observed no target bug in the bounded checks, and
[MONOLITH](monolith.md) observed no target bug in the bounded fixture
checks. Absence of a found bug here is not a claim that any target is
proved or bug-free.

## Limits of the whole set

Every model is a projection of a pinned source snapshot, not the target
program. A green checker run would prove the bounded standalone model
only; it would not prove Relic, Bedrock, Silicon, Ballot, or MONOLITH.
Targets were read-only: nothing was committed, pushed, or opened as a PR
or issue in any target repo for these reports. Bounds, abstractions, and
unmodelled behaviour differ per target and are recorded in each report
under its model-versus-implementation section.

## Reproduce a preflight

Each report lists its exact commands. The configurations are
[Relic](specs/relic/refutal.toml), [Bedrock](specs/bedrock/refutal.toml),
[Silicon](specs/silicon/refutal.toml), [Ballot](specs/ballot/refutal.toml),
and [MONOLITH](specs/monolith/refutal.toml). Listing and default runs are
safe without a solver; native runs require explicit opt-in and a matching
preinstalled checker. Inspect the JSON outcome, scope, and reason: a
timeout, missing dependency, or inadequate bound is not evidence of
correctness.
