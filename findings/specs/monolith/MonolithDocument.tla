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
OpenLineProbes == {Probe("open-lines", <<separators>>) : separators \in LineCounts}
SaveProbes ==
    {Probe("save", <<lines, a, b>>) :
        lines \in LineCounts, a \in ByteCounts, b \in ByteCounts}
EditByteProbes ==
    {Probe("edit-bytes", <<current, removed, inserted>>) :
        current \in ByteCounts, removed \in ByteCounts, inserted \in ByteCounts}
EditLineProbes ==
    {Probe("edit-lines", <<current, removed, inserted>>) :
        current \in LineCounts, removed \in LineCounts, inserted \in LineCounts}
Probes == ChunkProbes \cup OpenLineProbes \cup SaveProbes \cup EditByteProbes \cup EditLineProbes

ChunkOK(prior, incoming) ==
    prior <= ByteLimit /\ incoming <= ByteLimit - prior

Separators(lines) == IF lines = 0 THEN 0 ELSE lines - 1

SaveOK(lines, a, b) ==
    LET sep == Separators(lines)
    IN /\ lines <= LineLimit
       /\ sep <= ByteLimit
       /\ a <= ByteLimit - sep
       /\ b <= ByteLimit - sep - a

EditBytesOK(current, removed, inserted) ==
    LET retained == current - removed
    IN /\ removed <= current
       /\ retained <= ByteLimit
       /\ inserted <= ByteLimit - retained

EffectiveLines(current) == IF current = 0 THEN 1 ELSE current

EditLinesOK(current, removed, inserted) ==
    LET total == EffectiveLines(current)
        retained == total - removed
    IN /\ removed <= total - 1
       /\ retained <= LineLimit
       /\ inserted <= LineLimit - retained

Guard(p) ==
    CASE p.kind = "chunk" -> ChunkOK(p.n[1], p.n[2])
      [] p.kind = "open-lines" -> p.n[1] < LineLimit
      [] p.kind = "save" -> SaveOK(p.n[1], p.n[2], p.n[3])
      [] p.kind = "edit-bytes" -> EditBytesOK(p.n[1], p.n[2], p.n[3])
      [] p.kind = "edit-lines" -> EditLinesOK(p.n[1], p.n[2], p.n[3])

Expected(p) ==
    CASE p.kind = "chunk" -> p.n[1] + p.n[2] <= ByteLimit
      [] p.kind = "open-lines" -> p.n[1] + 1 <= LineLimit
      [] p.kind = "save" -> /\ p.n[1] <= LineLimit
                            /\ Separators(p.n[1]) + p.n[2] + p.n[3] <= ByteLimit
      [] p.kind = "edit-bytes" -> /\ p.n[2] <= p.n[1]
                                  /\ p.n[1] - p.n[2] + p.n[3] <= ByteLimit
      [] p.kind = "edit-lines" -> /\ p.n[2] < EffectiveLines(p.n[1])
                                  /\ EffectiveLines(p.n[1]) - p.n[2] + p.n[3] <= LineLimit

Init == \E selected \in Probes:
    /\ probe = selected
    /\ accepted = Guard(selected)

Next == UNCHANGED vars
Spec == Init /\ [][Next]_vars

ExpectedAcceptance == accepted = Expected(probe)
====
