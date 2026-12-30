# Ballot findings (RF-014)

Target: [DanielMellen-University/Ballot at `a38b4311`](https://github.com/DanielMellen-University/Ballot/tree/a38b43119fd2a3dd5c066066296dba7a1b5174af), read-only inspection of the pinned source. The target was not built, changed, run as a cluster, or given any commit, PR, or issue. Specs, configs, and tests live in Refutal under `findings/specs/ballot/`.

## Invariants

From `src/election.rs` and `DESIGN.md` at the pin, the bounded model checks:

- At most one leader per term (`OneLeaderPerTerm`).
- One vote per voter per term (`OneVotePerTerm`): a peer grants only when it has not voted for someone else in that term.
- A leader holds votes from a majority (`LeaderHasMajority`, majority is `cluster_size / 2 + 1`).
- Terms never go backwards for a node (`TermsNeverGoBackwards`).

Vote granting also keeps Ballot's log-freshness gate: `log_up_to_date` compares last log term first, then length. The model abstracts each node's log end as one rank (`LogEnds`) preserving that order for the modeled ends, so a candidate with a staler log cannot collect that vote.

## Checks and results

The [Refutal configuration](specs/ballot/refutal.toml) pins three TLC checks over `BallotElection.tla`: `ballot-election-three` (3 nodes, terms to 2, log ranks 2/1/0), `ballot-election-five` (5 nodes, terms to 2, log ranks 2/2/1/0/0), and `ballot-election-one` (1 node, terms to 2). Run with one already installed, explicitly SHA-256-pinned TLC jar:

```sh
python -m refutal list --config findings/specs/ballot/refutal.toml --json
python -m refutal run --config findings/specs/ballot/refutal.toml --allow-tlc --strict --check ballot-election-three --check ballot-election-one
python -m refutal run --config findings/specs/ballot/refutal.toml --allow-tlc --strict --check ballot-election-five
```

**Native verdict: not run.** No trusted TLC jar was installed or configured in the verification environment (no Java, no `REFUTAL_TLC_JAR` pin), so the adapter returned skipped/not-run for every check. No property is reported as proved, no counterexample was produced, and no Ballot implementation bug was established. The recorded adapter evidence is in [preflight.json](specs/ballot/preflight.json).

### Corroboration, not a formal result

An exhaustive Python mirror of the model transitions runs in CI (`tests/test_ballot_findings.py`). It explored 1,180 states and 2,330 edges for the three-node profile, 3,534 states with equal log ranks, and 5 states for one node, checking one leader per term, one vote per term, majority, and term monotonicity in every state. The five-node mirror explored 783,305 states and 2,868,555 edges in the same CI test. These counts describe the mirror, not a TLC run and not the Rust code.

## Model versus Rust code

The model covers campaign, vote granting, majority win, and advancing to a higher observed term (`ObserveHigherTerm`, mirroring `observe_term` on a request or reply: observing the higher term first steps the node down to follower and clears its prior vote and leader role, so the vote can then still be rejected for a stale log, but not for the cleared prior vote; delivery is abstracted to observing any peer term, an over-approximation). It does not cover randomized timeouts, message loss or reordering, persistence and restart, log replication and commit, membership changes, snapshots, or linearizable reads. Log freshness is a fixed rank per node, not a growing log. A green TLC run would prove the bounded model only; it would not prove Ballot.

No target bug was observed by these bounded checks. That is not a claim that Ballot is proved or bug-free.

Part of the [findings overview](README.md) across all five targets.
