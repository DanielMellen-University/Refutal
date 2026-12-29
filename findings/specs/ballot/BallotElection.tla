----------------------------- MODULE BallotElection -----------------------------
EXTENDS Naturals, FiniteSets, Sequences

(***************************************************************************)
(* Bounded model of Ballot leader election (src/election.rs at the pin).  *)
(* Campaign increments the term and self-votes; a peer grants only when   *)
(* it has not voted for someone else in that term and the candidate log   *)
(* rank is at least its own. LogEnds abstracts the (last log term, last   *)
(* log index) pair as one rank preserving log_up_to_date order.           *)
(***************************************************************************)

CONSTANTS NodeCount, MaxTerm, LogEnds
ASSUME /\ NodeCount \in 1..5
       /\ MaxTerm \in 1..3
       /\ Len(LogEnds) = NodeCount

(* Profile log ranks. TLC config files cannot assign tuple literals to a
   constant, so each .cfg overrides LogEnds with one of these definitions,
   e.g. LogEnds <- LogEndsThree. *)
LogEndsOne == <<0>>
LogEndsThree == <<2, 1, 0>>
LogEndsFive == <<2, 2, 1, 0, 0>>

Nodes == 1..NodeCount
Terms == 0..MaxTerm
ElectionTerms == 1..MaxTerm
Majority == (NodeCount \div 2) + 1

VARIABLES peers, voteAudit, termAudit, elected

vars == <<peers, voteAudit, termAudit, elected>>

Init ==
    /\ peers = [n \in Nodes |-> [term |-> 0, role |-> "follower",
                                 vote |-> 0, seen |-> {}]]
    /\ voteAudit = [t \in ElectionTerms |-> [n \in Nodes |-> {}]]
    /\ termAudit = [n \in Nodes |-> {0}]
    /\ elected = [t \in ElectionTerms |-> {}]

Campaign(n) ==
    LET t == peers[n].term + 1
    IN  /\ peers[n].role # "leader"
        /\ t \in ElectionTerms
        /\ peers' = [peers EXCEPT ![n] = [term |-> t, role |-> "candidate",
                                           vote |-> n, seen |-> {n}]]
        /\ voteAudit' = [voteAudit EXCEPT ![t][n] = @ \cup {n}]
        /\ termAudit' = [termAudit EXCEPT ![n] = @ \cup {t}]
        /\ UNCHANGED elected

Grant(v, c) ==
    LET t == peers[c].term
    IN  /\ v # c
        /\ peers[c].role = "candidate"
        /\ t >= peers[v].term
        /\ t \in ElectionTerms
        /\ peers[v].vote = 0 \/ peers[v].term < t \/ peers[v].vote = c
        /\ peers[v].role # "leader" \/ peers[v].term < t
        /\ LogEnds[c] >= LogEnds[v]
        /\ v \notin peers[c].seen
        /\ peers' = [peers EXCEPT
              ![v] = [term |-> t, role |-> "follower", vote |-> c,
                      seen |-> peers[v].seen],
              ![c] = [term |-> t, role |-> "candidate", vote |-> c,
                      seen |-> peers[c].seen \cup {v}]]
        /\ voteAudit' = [voteAudit EXCEPT ![t][c] = @ \cup {v}]
        /\ termAudit' = [termAudit EXCEPT ![v] = @ \cup {t}]
        /\ UNCHANGED elected

ObserveHigherTerm(n) ==
    (* observe_term in the pinned Rust: a request or reply carrying a
       higher term advances this node to that term and back to follower
       with its vote cleared, even when the vote itself is then rejected
       (stale log, already voted, or leader). Message delivery is
       abstracted: any peer term may be observed, which over-approximates
       the reachable states for the safety invariants. *)
    \E m \in Nodes:
        /\ peers[m].term > peers[n].term
        /\ peers' = [peers EXCEPT ![n] = [term |-> peers[m].term,
                                           role |-> "follower", vote |-> 0,
                                           seen |-> {}]]
        /\ termAudit' = [termAudit EXCEPT ![n] = @ \cup {peers[m].term}]
        /\ UNCHANGED <<voteAudit, elected>>

BecomeLeader(n) ==
    /\ peers[n].role = "candidate"
    /\ Cardinality(peers[n].seen) >= Majority
    /\ peers' = [peers EXCEPT ![n] = [term |-> peers[n].term, role |-> "leader",
                                       vote |-> n, seen |-> peers[n].seen]]
    /\ elected' = [elected EXCEPT ![peers[n].term] = @ \cup {n}]
    /\ UNCHANGED <<voteAudit, termAudit>>

Next == (\E n \in Nodes: Campaign(n) \/ BecomeLeader(n) \/ ObserveHigherTerm(n))
        \/ (\E v, c \in Nodes: Grant(v, c))
        \/ UNCHANGED vars

Spec == Init /\ [][Next]_vars

TypeOK ==
    /\ peers \in [Nodes -> [term: Terms, role: {"follower", "candidate", "leader"},
                             vote: Nodes \cup {0}, seen: SUBSET Nodes]]
    /\ voteAudit \in [ElectionTerms -> [Nodes -> SUBSET Nodes]]
    /\ termAudit \in [Nodes -> SUBSET Terms]
    /\ elected \in [ElectionTerms -> SUBSET Nodes]

OneLeaderPerTerm ==
    \A t \in ElectionTerms: Cardinality(elected[t]) <= 1

OneVotePerTerm ==
    \A t \in ElectionTerms, v \in Nodes, a, b \in Nodes:
        v \in voteAudit[t][a] /\ v \in voteAudit[t][b] => a = b

LeaderHasMajority ==
    \A t \in ElectionTerms, n \in Nodes:
        n \in elected[t] => Cardinality(voteAudit[t][n]) >= Majority

TermsNeverGoBackwards ==
    \A n \in Nodes:
        /\ peers[n].term \in termAudit[n]
        /\ \A t \in termAudit[n]: t <= peers[n].term
=============================================================================
