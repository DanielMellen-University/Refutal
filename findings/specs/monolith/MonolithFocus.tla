---- MODULE MonolithFocus ----
EXTENDS Naturals, Sequences

CONSTANTS Slots, NoFocus
VARIABLES stack, focus

vars == <<stack, focus>>
Windows == 1..Slots

Positions(s) == 1..Len(s)
Present(s) == {s[i] : i \in Positions(s)}
Remove(s, w) == SelectSeq(s, LAMBDA elem: elem # w)

Init == /\ stack = <<>>
        /\ focus = NoFocus

Raise(w) ==
    /\ w \in Windows
    /\ stack' = Append(Remove(stack, w), w)
    /\ focus' = w

Next == \E w \in Windows: Raise(w)

Spec == Init /\ [][Next]_vars

TypeOK == /\ stack \in Seq(Windows)
          /\ focus \in Windows \cup {NoFocus}

FocusIsLive == focus = NoFocus \/ focus \in Present(stack)
====
