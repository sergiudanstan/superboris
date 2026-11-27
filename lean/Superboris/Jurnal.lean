/-!
# Lanțul de hash-uri din `log/evenimente.jsonl`

Modelul lui `Rulare.log` și al lui `verifica_lant` din graf/scripts/graf.py, pentru un jurnal scris de la zero (fără
rânduri vechi fără `prev` și fără rânduri rupte, pe care codul le tratează separat). Un rând are un conținut și câmpul
`prev`; `H` e hash-ul unui rând întreg (în cod, SHA-256 pe textul JSON); `zero` e `prev` al primului rând.

Despre `H` nu se presupune că e injectivă (niciun hash real nu e: are mai multe intrări decât valori). Fiecare
teoremă cere doar ce îi trebuie: rândul pus în locul altuia nu are același hash ca rândul înlocuit (`H r' ≠ H l[i]`),
adică exact absența unei coliziuni găsite anume, pe care SHA-256 o face practic imposibilă.
-/

namespace Superboris.Jurnal

structure Rand (α β : Type) where
  corp : α
  prev : β
  deriving DecidableEq

set_option linter.unusedSectionVars false

variable {α β : Type} [DecidableEq β]

/-- Bucla din `verifica_lant`: fiecare `prev` trebuie să fie hash-ul rândului de dinainte. -/
def lantDela (H : Rand α β → β) : β → List (Rand α β) → Bool
  | _, [] => true
  | p, r :: rs => r.prev == p && lantDela H (H r) rs

def lantValid (H : Rand α β → β) (zero : β) (l : List (Rand α β)) : Bool := lantDela H zero l

/-- Capătul lanțului: hash-ul ultimului rând (`capat_jurnal`), `zero` pentru un jurnal gol. -/
def capat (H : Rand α β → β) (zero : β) : List (Rand α β) → β
  | [] => zero
  | r :: rs => capat H (H r) rs

/-- `Rulare.log`: rândul nou primește în `prev` capătul lanțului. -/
def adauga (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (c : α) : List (Rand α β) :=
  l ++ [⟨c, capat H zero l⟩]

theorem lantDela_append (H : Rand α β → β) (p : β) (l : List (Rand α β)) (r : Rand α β) :
    lantDela H p (l ++ [r]) = (lantDela H p l && r.prev == capat H p l) := by
  induction l generalizing p with
  | nil => simp [lantDela, capat]
  | cons a rs ih => simp [lantDela, capat, ih, Bool.and_assoc]

/-- **Un jurnal scris doar prin `log` trece verificarea** (fără alarme false). -/
theorem log_pastreaza_lantul (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (c : α)
    (h : lantValid H zero l = true) : lantValid H zero (adauga H zero l c) = true := by
  simp only [lantValid] at h
  simp [lantValid, adauga, lantDela_append, h]

theorem lantDela_set (H : Rand α β → β) :
    ∀ (l : List (Rand α β)) (p : β) (i : Nat) (r' : Rand α β) (hi : i + 1 < l.length),
      lantDela H p l = true → H r' ≠ H l[i] → lantDela H p (l.set i r') = false := by
  intro l
  induction l with
  | nil => intro p i r' hi; simp at hi
  | cons a rs ih =>
    intro p i r' hi hv hne
    simp only [lantDela, Bool.and_eq_true, beq_iff_eq] at hv
    obtain ⟨_, hrest⟩ := hv
    cases i with
    | zero =>
      cases rs with
      | nil => simp at hi
      | cons b rs' =>
        simp only [List.set_cons_zero, lantDela, Bool.and_eq_false_iff, beq_eq_false_iff_ne]
        right; left
        simp only [lantDela, Bool.and_eq_true, beq_iff_eq] at hrest
        intro hb
        exact hne (by simpa using (hrest.1 ▸ hb).symm)
    | succ j =>
      simp only [List.set_cons_succ, lantDela, Bool.and_eq_false_iff]
      right
      exact ih (H a) j r' (by simp at hi; omega) hrest (by simpa using hne)

/-- **Un rând modificat singur, în afară de ultimul, e prins:** dacă jurnalul trecea verificarea și un rând care nu e
ultimul e înlocuit cu unul care nu are același hash, iar restul jurnalului rămâne neatins, verificarea pică. Cine
rescrie și rândurile următoare (recalculând fiecare `prev`) nu e acoperit: hash-ul nu are cheie. -/
theorem modificare_prinsa (H : Rand α β → β) (zero : β) (l : List (Rand α β))
    (i : Nat) (r' : Rand α β) (hi : i + 1 < l.length) (hv : lantValid H zero l = true) (hcol : H r' ≠ H l[i]) :
    lantValid H zero (l.set i r') = false :=
  lantDela_set H l zero i r' hi hv hcol

theorem lantDela_set_ultim (H : Rand α β → β) :
    ∀ (l : List (Rand α β)) (p : β) (r' : Rand α β) (hl : 0 < l.length),
      r'.prev = l[l.length - 1].prev → lantDela H p (l.set (l.length - 1) r') = lantDela H p l := by
  intro l
  induction l with
  | nil => intro p r' hl; simp at hl
  | cons a rs ih =>
    intro p r' _ hp
    cases rs with
    | nil => simp_all [lantDela]
    | cons b rs' =>
      have hlen : (a :: b :: rs').length - 1 = (b :: rs').length - 1 + 1 := by simp
      rw [hlen, List.set_cons_succ]
      simp only [lantDela]
      rw [ih (H a) r' (by simp) (by simpa using hp)]
      rfl

/-- **Limita fără ancoră:** ultimul rând poate fi rescris (cu același `prev`) fără ca lanțul să se rupă. De aceea
`stare.json` ține ancora (numărul de rânduri și hash-ul ultimului). -/
theorem ultimul_rand_nu_e_prins_fara_ancora (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (r' : Rand α β)
    (hl : 0 < l.length) (hp : r'.prev = l[l.length - 1].prev) :
    lantValid H zero (l.set (l.length - 1) r') = lantValid H zero l :=
  lantDela_set_ultim H l zero r' hl hp

theorem capat_set_ultim (H : Rand α β → β) :
    ∀ (l : List (Rand α β)) (p : β) (r' : Rand α β) (_hl : 0 < l.length),
      capat H p (l.set (l.length - 1) r') = H r' := by
  intro l
  induction l with
  | nil => intro p r' hl; simp at hl
  | cons a rs ih =>
    intro p r' _
    cases rs with
    | nil => simp [capat]
    | cons b rs' =>
      have hlen : (a :: b :: rs').length - 1 = (b :: rs').length - 1 + 1 := by simp
      rw [hlen, List.set_cons_succ]
      simp only [capat]
      exact ih (H a) r' (by simp)

theorem capat_ultim (H : Rand α β → β) :
    ∀ (l : List (Rand α β)) (p : β) (hl : 0 < l.length), capat H p l = H l[l.length - 1] := by
  intro l
  induction l with
  | nil => intro p hl; simp at hl
  | cons a rs ih =>
    intro p _
    cases rs with
    | nil => simp [capat]
    | cons b rs' =>
      show capat H (H a) (b :: rs') = _
      rw [ih (H a) (by simp)]
      simp

/-- Verificarea cu ancoră (`graf.py lant` cu `stare.json`): lanțul e întreg, jurnalul are cel puțin `n` rânduri, iar
rândul `n` are hash-ul `h` (`zero` pentru `n = 0`). În cod, ancora se scrie la fiecare `salveaza`, deci poate rămâne
în urma ultimelor rânduri. -/
def lantAncorat (H : Rand α β → β) (zero : β) (n : Nat) (h : β) (l : List (Rand α β)) : Bool :=
  lantValid H zero l && decide (n ≤ l.length) && capat H zero (l.take n) == h

/-- **Un jurnal intact trece și verificarea cu ancoră** (fără alarme false): cu ancora la zi pe rândul `n`, verificarea
cu ancoră dă exact cât verificarea lanțului. -/
theorem ancora_intacta_trece (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat) (hn : n ≤ l.length) :
    lantAncorat H zero n (capat H zero (l.take n)) l = lantValid H zero l := by
  simp [lantAncorat, hn]

/-- **O coadă tăiată sub ancoră e prinsă:** dacă jurnalul are mai puțin de `n` rânduri, verificarea cu ancoră pică
(„coada a fost tăiată” în `verifica_lant`). -/
theorem ancora_peste_lungime_respinsa (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat) (h : β)
    (hn : l.length < n) : lantAncorat H zero n h l = false := by
  have : decide (n ≤ l.length) = false := by simp; omega
  simp [lantAncorat, this]

/-- **Cu ancora, orice rând până la cel ancorat e prins**, inclusiv rândul ancorat însuși (care poate fi ultimul). -/
theorem cu_ancora_modificare_prinsa (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat)
    (hn : n ≤ l.length) (hv : lantValid H zero l = true) (i : Nat) (hi : i < n) (r' : Rand α β)
    (hcol : H r' ≠ H (l[i]'(by omega))) :
    lantAncorat H zero n (capat H zero (l.take n)) (l.set i r') = false := by
  by_cases hlast : i + 1 < l.length
  · simp [lantAncorat, modificare_prinsa H zero l i r' hlast hv hcol]
  · have hn' : n = l.length := by omega
    have hi' : i = l.length - 1 := by omega
    subst hn' hi'
    have h0 : 0 < l.length := by omega
    simp only [lantAncorat, Bool.and_eq_false_iff, beq_eq_false_iff_ne]
    right
    rw [List.take_of_length_le (by simp), List.take_of_length_le (by simp),
      capat_set_ultim H l zero r' h0, capat_ultim H l zero h0]
    exact hcol

/-- **Limita ancorei:** un rând scris după ultima salvare (după rândul `n`) nu e acoperit de ea. Ultimul rând al unui
jurnal mai lung decât ancora poate fi rescris, cu același `prev`, fără ca verificarea cu ancoră să pice. -/
theorem dupa_ancora_nu_e_prins (H : Rand α β → β) (zero : β) (l : List (Rand α β)) (n : Nat) (h : β)
    (hn : n < l.length) (r' : Rand α β) (hp : r'.prev = (l[l.length - 1]'(by omega)).prev) :
    lantAncorat H zero n h (l.set (l.length - 1) r') = lantAncorat H zero n h l := by
  have h0 : 0 < l.length := by omega
  have htake : (l.set (l.length - 1) r').take n = l.take n := List.take_set_of_le (by omega)
  simp only [lantAncorat, lantValid, List.length_set, htake]
  rw [lantDela_set_ultim H l zero r' h0 hp]

end Superboris.Jurnal
