---- MODULE MonolithFocus ----
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS Slots, NoFocus
VARIABLES stack, minimized, focus

vars == <<stack, minimized, focus>>
Windows == 1..Slots

Positions(s) == 1..Len(s)
Present(s) == {s[i] : i \in Positions(s)}
Remove(s, w) == SelectSeq(s, LAMBDA elem: elem # w)
Top(s) == IF Len(s) = 0 THEN NoFocus ELSE s[Len(s)]
TopVisible(s, m) == Top(SelectSeq(s, LAMBDA elem: elem \notin m))
Promote(s, m) ==
    LET selected == TopVisible(s, m)
    IN IF selected = NoFocus THEN s ELSE Append(Remove(s, selected), selected)

Init == /\ stack = <<>>
        /\ minimized = {}
        /\ focus = NoFocus

Create(w) ==
    /\ w \in Windows \ Present(stack)
    /\ stack' = Append(stack, w)
    /\ UNCHANGED minimized
    /\ focus' = w

Raise(w) ==
    /\ w \in Present(stack)
    /\ stack' = Append(Remove(stack, w), w)
    /\ minimized' = minimized \ {w}
    /\ focus' = w

Close(w) ==
    /\ w \in Present(stack)
    /\ minimized' = minimized \ {w}
    /\ LET survivors == Remove(stack, w)
       IN IF focus = w
          THEN /\ focus' = TopVisible(survivors, minimized')
               /\ stack' = Promote(survivors, minimized')
          ELSE /\ focus' = focus
               /\ stack' = survivors

Minimize(w) ==
    /\ w \in Present(stack) \ minimized
    /\ minimized' = minimized \cup {w}
    /\ IF focus = w
       THEN /\ focus' = TopVisible(stack, minimized')
            /\ stack' = Promote(stack, minimized')
       ELSE /\ focus' = focus
            /\ stack' = stack

Next == \E w \in Windows: Create(w) \/ Raise(w) \/ Close(w) \/ Minimize(w)

Spec == Init /\ [][Next]_vars

TypeOK == /\ stack \in Seq(Windows)
          /\ minimized \subseteq Present(stack)
          /\ focus \in Windows \cup {NoFocus}

FocusIsLive == focus = NoFocus \/ focus \in Present(stack) \ minimized
FocusIsTop == focus = TopVisible(stack, minimized)
UniqueWindowIds == Cardinality(Present(stack)) = Len(stack)
====
