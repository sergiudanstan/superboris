import Superboris

/-!
# Enunțurile teoremelor-cheie, fixate (tests/test_lean.py)

Fiecare `example` are tipul scris aici, independent de fișierul teoremei: dacă cineva slăbește concluzia sau întărește
ipotezele unei teoreme, tipul nu mai se potrivește și acest fișier nu mai compilează. Așa, o garanție din README nu
stă doar pe citirea enunțului. Lista acoperă toate teoremele din `Axiome.lean`, plus `inainte_de_aprobat`.
-/

open Superboris Superboris.Jurnal

-- Tranzitii.lean
example : tranzitii .asteapta = [.blocat, .esuat, .ruleaza] ∧ tranzitii .ruleaza = [.aprobat, .coordonare, .esuat] ∧
    tranzitii .coordonare = [.aprobat, .esuat] ∧ tranzitii .aprobat = [] ∧ tranzitii .esuat = [] ∧
    tranzitii .blocat = [] := tranzitii_spec
example : ∀ (s : Stare), permis s .aprobat = true → s = .ruleaza ∨ s = .coordonare ∨ s = .aprobat :=
  inainte_de_aprobat
example : ∀ (s : Stare), permis s .coordonare = true → s = .ruleaza ∨ s = .coordonare := inainte_de_coordonare
example : ∀ {rest : List Stare}, Drum (.aprobat :: rest) → Stare.ruleaza ∈ rest := aprobat_doar_dupa_ruleaza
example : ∀ {rest : List Stare}, Drum (.aprobat :: rest) →
    Stare.ruleaza ∈ rest.takeWhile (fun x => x != .asteapta) := aprobat_doar_dupa_ruleaza_de_la_reluare
example : permis .asteapta .aprobat = false ∧ permis .esuat .aprobat = false ∧ permis .blocat .ruleaza = false ∧
    permis .coordonare .ruleaza = false ∧ permis .aprobat .esuat = false ∧ permis .asteapta .coordonare = false :=
  refuzate
example : ∀ (s : Stare), permis s .asteapta = true := reluare_mereu_permisa

-- Cvorum.lean
example : ∀ (d : Stare), pending d = true ↔ d = .asteapta ∨ d = .ruleaza ∨ d = .coordonare := pending_spec
example : ∀ (deps : List Stare) (k : Nat), decizie deps (some k) = .porneste → ∀ d ∈ deps, pending d = false :=
  cvorum_nu_porneste_inainte
example : ∀ (deps : List Stare) (k : Nat), k ≤ deps.length → (∀ d ∈ deps, d = .aprobat) →
    decizie deps (some k) = .porneste := cvorum_porneste_cu_toate_aprobate
example : ∀ (deps : List Stare) (k : Nat), decizie deps (some k) = .blocheaza →
    (∀ d ∈ deps, pending d = false) ∧ nrAprobate deps < k := cvorum_blocheaza_doar_fara_sansa
example : ∀ (deps : List Stare), decizie deps none = .porneste → nrAprobate deps = deps.length :=
  fara_cvorum_porneste_doar_cu_toate
example : ∀ (deps : List Stare), (∀ d ∈ deps, d = .aprobat) → decizie deps none = .porneste :=
  fara_cvorum_porneste_cu_toate
example : ∀ (deps : List Stare), decizie deps none = .blocheaza ↔ ∃ d ∈ deps, d = .esuat ∨ d = .blocat :=
  fara_cvorum_blocheaza_iff
example : ∀ (deps : List Stare) (k : Option Nat), decizie deps k = .asteapta → ∃ d ∈ deps, pending d = true :=
  asteapta_doar_cu_dependente_in_lucru

-- Jurnal.lean
section
variable {α β : Type} [DecidableEq β]
example : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (c : α),
    lantValid H zero l = true → lantValid H zero (adauga H zero l c) = true := log_pastreaza_lantul
example : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (i : Nat) (r' : Rand α β) (hi : i + 1 < l.length),
    lantValid H zero l = true → H r' ≠ H l[i] → lantValid H zero (l.set i r') = false := modificare_prinsa
example : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (r' : Rand α β) (hl : 0 < l.length),
    r'.prev = l[l.length - 1].prev → lantValid H zero (l.set (l.length - 1) r') = lantValid H zero l :=
  ultimul_rand_nu_e_prins_fara_ancora
example : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat) (h : β),
    l.length < n → lantAncorat H zero n h l = false := ancora_peste_lungime_respinsa
example : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat), n ≤ l.length →
    lantAncorat H zero n (capat H zero (l.take n)) l = lantValid H zero l := ancora_intacta_trece
example : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat) (hn : n ≤ l.length),
    lantValid H zero l = true → ∀ (i : Nat) (hi : i < n) (r' : Rand α β),
    H r' ≠ H (l[i]'(by omega)) → lantAncorat H zero n (capat H zero (l.take n)) (l.set i r') = false :=
  cu_ancora_modificare_prinsa
example : ∀ (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat) (h : β) (hn : n < l.length)
    (r' : Rand α β), r'.prev = (l[l.length - 1]'(by omega)).prev →
    lantAncorat H zero n h (l.set (l.length - 1) r') = lantAncorat H zero n h l := dupa_ancora_nu_e_prins
end
