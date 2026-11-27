import Superboris

/-!
# Enunțurile teoremelor-cheie, fixate (tests/test_lean.py)

Fiecare `example` are tipul scris aici, independent de fișierul teoremei: dacă cineva slăbește concluzia sau întărește
ipotezele unei teoreme, tipul nu mai se potrivește și acest fișier nu mai compilează. Așa, o garanție din README
(de exemplu „de la ultima reluare”) nu stă doar pe citirea enunțului.
-/

open Superboris Superboris.Jurnal

example : ∀ {rest : List Stare}, Drum (.aprobat :: rest) →
    Stare.ruleaza ∈ rest.takeWhile (fun x => x != .asteapta) :=
  aprobat_doar_dupa_ruleaza_de_la_reluare

example : ∀ (deps : List Stare) (k : Nat), decizie deps (some k) = .porneste → ∀ d ∈ deps, pending d = false :=
  cvorum_nu_porneste_inainte

example : ∀ (deps : List Stare) (k : Option Nat), decizie deps k = .asteapta → ∃ d ∈ deps, pending d = true :=
  asteapta_doar_cu_dependente_in_lucru

example : ∀ (deps : List Stare), decizie deps none = .blocheaza ↔ ∃ d ∈ deps, d = .esuat ∨ d = .blocat :=
  fara_cvorum_blocheaza_iff

example {α β : Type} [DecidableEq β] : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (i : Nat)
    (r' : Rand α β) (hi : i + 1 < l.length), lantValid H zero l = true → H r' ≠ H l[i] →
    lantValid H zero (l.set i r') = false :=
  modificare_prinsa

example {α β : Type} [DecidableEq β] : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat)
    (hn : n ≤ l.length), lantValid H zero l = true → ∀ (i : Nat) (hi : i < n) (r' : Rand α β),
    H r' ≠ H (l[i]'(by omega)) → lantAncorat H zero n (capat H zero (l.take n)) (l.set i r') = false :=
  cu_ancora_modificare_prinsa
