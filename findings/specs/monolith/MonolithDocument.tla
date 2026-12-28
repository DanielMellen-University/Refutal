---- MODULE MonolithDocument ----
EXTENDS Naturals, Sequences

CONSTANTS ByteLimit, LineLimit
VARIABLES probe, accepted

vars == <<probe, accepted>>
Around(limit) == {0, 1, limit - 1, limit, limit + 1}
ByteCounts == Around(ByteLimit)
LineCounts == Around(LineLimit)
Probe(kind, n) == [kind |-> kind, n |-> n]

ChunkProbes ==
    {Probe("chunk", <<prior, incoming>>) :
        prior \in ByteCounts, incoming \in ByteCounts}
Probes == ChunkProbes

ChunkOK(prior, incoming) ==
    prior <= ByteLimit /\ incoming <= ByteLimit - prior

Guard(p) ==
    CASE p.kind = "chunk" -> ChunkOK(p.n[1], p.n[2])

Expected(p) ==
    CASE p.kind = "chunk" -> p.n[1] + p.n[2] <= ByteLimit

Init == \E selected \in Probes:
    /\ probe = selected
    /\ accepted = Guard(selected)

Next == UNCHANGED vars
Spec == Init /\ [][Next]_vars

ExpectedAcceptance == accepted = Expected(probe)
====
