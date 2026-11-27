import Superboris.Generat

/-!
# Decizia dispecerului pentru un nod care așteaptă

Modelul lui `decizie_dependente(deps, k)` din graf/scripts/graf.py, folosită de dispecer și de `deblocheaza`.
`deps` sunt stările dependențelor, `k` e câmpul `cvorum` al nodului (`none` dacă lipsește).
-/

namespace Superboris

inductive Decizie where
  | porneste | asteapta | blocheaza
  deriving DecidableEq, Repr

def Decizie.nume : Decizie → String
  | .porneste => "porneste"
  | .asteapta => "asteapta"
  | .blocheaza => "blocheaza"

/-- Câte dependențe sunt aprobate (`sum(d == "aprobat" for d in deps)`). -/
def nrAprobate (deps : List Stare) : Nat := (deps.filter (· == .aprobat)).length

/-- Transcrierea lui `decizie_dependente`. -/
def decizie (deps : List Stare) : Option Nat → Decizie
  | none =>
    if nrAprobate deps = deps.length then .porneste
    else if deps.any (fun d => d == .esuat || d == .blocat) then .blocheaza
    else .asteapta
  | some k =>
    if deps.any pending then .asteapta
    else if nrAprobate deps ≥ k then .porneste
    else .blocheaza

/-- `deblocheaza` eliberează un nod blocat exact când dispecerul nu l-ar bloca la loc: aceeași funcție decide. -/
def liber (deps : List Stare) (k : Option Nat) : Bool := decizie deps k != .blocheaza

theorem nrAprobate_le (deps : List Stare) : nrAprobate deps ≤ deps.length := by
  unfold nrAprobate
  exact List.length_filter_le _ _

theorem nrAprobate_toate {deps : List Stare} (h : ∀ d ∈ deps, d = .aprobat) : nrAprobate deps = deps.length := by
  unfold nrAprobate
  rw [List.filter_eq_self.mpr]
  intro d hd
  simp [h d hd]

/-- **Cu cvorum, un nod nu pornește cât o dependență e încă în lucru** (`asteapta`, `ruleaza`, `coordonare`):
sinteza unei analize nu începe înaintea ultimei lentile. -/
theorem cvorum_nu_porneste_inainte (deps : List Stare) (k : Nat) (h : decizie deps (some k) = .porneste) :
    ∀ d ∈ deps, pending d = false := by
  intro d hd
  simp only [decizie] at h
  split at h
  · cases h
  · rename_i hp
    cases hd' : pending d
    · rfl
    · exact absurd (List.any_eq_true.mpr ⟨d, hd, hd'⟩) hp

/-- **Cu cvorum, un nod pornește când toate dependențele sunt aprobate** (pentru orice `cvorum` valid,
`k ≤ len(depinde_de)`, cum cere `verifica_graf`). -/
theorem cvorum_porneste_cu_toate_aprobate (deps : List Stare) (k : Nat) (hk : k ≤ deps.length)
    (h : ∀ d ∈ deps, d = .aprobat) : decizie deps (some k) = .porneste := by
  have hn := nrAprobate_toate h
  have hp : deps.any pending = false := by
    rw [Bool.eq_false_iff]
    intro hany
    obtain ⟨d, hd, hpd⟩ := List.any_eq_true.mp hany
    rw [h d hd] at hpd
    cases hpd
  simp [decizie, hp, hn, hk]

/-- **Blocarea cu cvorum e definitivă cât nu se reprogramează nimic:** un nod e blocat doar când toate dependențele
s-au încheiat și mai puțin de k sunt aprobate, deci numărul de aprobate nu mai poate crește singur. -/
theorem cvorum_blocheaza_doar_fara_sansa (deps : List Stare) (k : Nat) (h : decizie deps (some k) = .blocheaza) :
    (∀ d ∈ deps, pending d = false) ∧ nrAprobate deps < k := by
  simp only [decizie] at h
  split at h
  · cases h
  · rename_i hp
    split at h
    · cases h
    · rename_i hlt
      refine ⟨fun d hd => ?_, by omega⟩
      cases hd' : pending d
      · rfl
      · exact absurd (List.any_eq_true.mpr ⟨d, hd, hd'⟩) hp

/-- Fără cvorum, un nod pornește doar când toate dependențele sunt aprobate. -/
theorem fara_cvorum_porneste_doar_cu_toate (deps : List Stare) (h : decizie deps none = .porneste) :
    nrAprobate deps = deps.length := by
  simp only [decizie] at h
  split at h
  · assumption
  · split at h <;> cases h

/-- Fără cvorum, toate dependențele aprobate pornesc nodul. -/
theorem fara_cvorum_porneste_cu_toate (deps : List Stare) (h : ∀ d ∈ deps, d = .aprobat) :
    decizie deps none = .porneste := by
  simp [decizie, nrAprobate_toate h]

/-- **`deblocheaza` nu se bate cu dispecerul:** un nod eliberat nu e blocat la loc de aceleași dependențe, iar un nod
pe care dispecerul l-ar bloca nu e eliberat. -/
theorem deblocare_consecventa (deps : List Stare) (k : Option Nat) :
    liber deps k = true ↔ decizie deps k ≠ .blocheaza := by
  simp [liber]

end Superboris
