----------------------------- MODULE BallotElection -----------------------------
EXTENDS Naturals, FiniteSets

CONSTANTS NodeCount, MaxTerm
ASSUME /\ NodeCount \in 1..5
       /\ MaxTerm \in 1..3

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

Next == (\E n \in Nodes: Campaign(n)) \/ UNCHANGED vars

Spec == Init /\ [][Next]_vars

TypeOK ==
    /\ peers \in [Nodes -> [term: Terms, role: {"follower", "candidate", "leader"},
                             vote: Nodes \cup {0}, seen: SUBSET Nodes]]
    /\ voteAudit \in [ElectionTerms -> [Nodes -> SUBSET Nodes]]
    /\ termAudit \in [Nodes -> SUBSET Terms]
    /\ elected \in [ElectionTerms -> SUBSET Nodes]
=============================================================================
