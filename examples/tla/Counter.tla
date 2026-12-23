---- MODULE Counter ----
EXTENDS Naturals

VARIABLE count

Init == count = 0
Advance == /\ count < 2
           /\ count' = count + 1
StayAtLimit == /\ count = 2
               /\ UNCHANGED count
Next == Advance \/ StayAtLimit
Spec == Init /\ [][Next]_count

WithinLimit == count <= 2
BelowLimit == count < 2
====
