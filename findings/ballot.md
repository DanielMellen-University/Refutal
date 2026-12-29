# Ballot findings (RF-014)

Target: [DanielMellen-University/Ballot at `a38b4311`](https://github.com/DanielMellen-University/Ballot/tree/a38b43119fd2a3dd5c066066296dba7a1b5174af), read-only inspection of the pinned source. The target was not built, changed, run as a cluster, or given any commit, PR, or issue. Specs, configs, and tests live in Refutal under `findings/specs/ballot/`.

## Invariants

From `src/election.rs` and `DESIGN.md` at the pin, the bounded model checks:

- At most one leader per term (`OneLeaderPerTerm`).
- One vote per voter per term (`OneVotePerTerm`): a peer grants only when it has not voted for someone else in that term.
- A leader holds votes from a majority (`LeaderHasMajority`, majority is `cluster_size / 2 + 1`).
- Terms never go backwards for a node (`TermsNeverGoBackwards`).

Vote granting also keeps Ballot's log-freshness gate: `log_up_to_date` compares last log term first, then length. The model abstracts each node's log end as one rank (`LogEnds`) preserving that order for the modeled ends, so a candidate with a staler log cannot collect that vote.
