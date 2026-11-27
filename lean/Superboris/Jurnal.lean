/-!
# Lanțul de hash-uri din `log/evenimente.jsonl`

Modelul lui `Rulare.log` și al lui `verifica_lant` din graf/scripts/graf.py, pentru un jurnal scris de la zero (fără
rânduri vechi fără `prev` și fără rânduri rupte, pe care codul le tratează separat). Un rând are un conținut și câmpul
`prev`; `H` e hash-ul unui rând întreg (în cod, SHA-256 pe textul JSON). Singura ipoteză despre `H` e că nu are
coliziuni (`Injectiv`); `zero` e `prev` al primului rând.
-/

namespace Superboris.Jurnal

structure Rand (α β : Type) where
  corp : α
  prev : β
  deriving DecidableEq

set_option linter.unusedSectionVars false

variable {α β : Type} [DecidableEq β]

def Injectiv {γ δ : Type} (f : γ → δ) : Prop := ∀ a b, f a = f b → a = b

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

theorem lantDela_set (H : Rand α β → β) (hinj : Injectiv H) :
    ∀ (l : List (Rand α β)) (p : β) (i : Nat) (r' : Rand α β) (hi : i + 1 < l.length),
      lantDela H p l = true → r' ≠ l[i] → lantDela H p (l.set i r') = false := by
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
        exact hne (hinj _ _ (hrest.1 ▸ hb).symm)
    | succ j =>
      simp only [List.set_cons_succ, lantDela, Bool.and_eq_false_iff]
      right
      exact ih (H a) j r' (by simp at hi; omega) hrest (by simpa using hne)

/-- **Orice rând modificat, în afară de ultimul, e prins:** dacă jurnalul trecea verificarea și un rând care nu e
ultimul e înlocuit cu altceva, verificarea pică. -/
theorem modificare_prinsa (H : Rand α β → β) (hinj : Injectiv H) (zero : β) (l : List (Rand α β))
    (i : Nat) (r' : Rand α β) (hi : i + 1 < l.length) (hv : lantValid H zero l = true) (hne : r' ≠ l[i]) :
    lantValid H zero (l.set i r') = false :=
  lantDela_set H hinj l zero i r' hi hv hne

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

/-- Verificarea cu ancoră (`graf.py lant` cu `stare.json`): lanțul e întreg și capătul e cel ancorat. -/
def lantAncorat (H : Rand α β → β) (zero : β) (h : β) (l : List (Rand α β)) : Bool :=
  lantValid H zero l && capat H zero l == h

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

/-- **Cu ancoră, orice rând modificat e prins**, inclusiv ultimul. -/
theorem cu_ancora_orice_modificare_prinsa (H : Rand α β → β) (hinj : Injectiv H) (zero : β) (l : List (Rand α β))
    (i : Nat) (r' : Rand α β) (hi : i < l.length) (hv : lantAncorat H zero (capat H zero l) l = true)
    (hne : r' ≠ l[i]) : lantAncorat H zero (capat H zero l) (l.set i r') = false := by
  simp only [lantAncorat, Bool.and_eq_true, beq_iff_eq] at hv
  by_cases hlast : i + 1 < l.length
  · simp [lantAncorat, modificare_prinsa H hinj zero l i r' hlast hv.1 hne]
  · have hi' : i = l.length - 1 := by omega
    subst hi'
    simp only [lantAncorat, Bool.and_eq_false_iff, beq_eq_false_iff_ne]
    right
    have h0 : 0 < l.length := by omega
    rw [capat_set_ultim H l zero r' h0, capat_ultim H l zero h0]
    intro h
    exact hne (hinj _ _ h)

end Superboris.Jurnal
