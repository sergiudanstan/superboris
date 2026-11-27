import Superboris.Generat

/-!
# Tranzițiile de stare ale unui nod

Modelul lui `Rulare.trece` din graf/scripts/graf.py: o schimbare de stare se aplică doar dacă noua stare e aceeași,
e `asteapta` (reluare, reprogramare) sau apare în `TRANZITII` pentru starea veche. Tabelul vine din `Generat.lean`,
scris din cod de `genereaza.py`: dacă cineva schimbă `TRANZITII` astfel încât proprietățile de mai jos să nu mai țină,
demonstrațiile nu mai compilează.
-/

namespace Superboris

/-- Exact condiția din `Rulare.trece`: `status == vechi or status == "asteapta" or status in TRANZITII[vechi]`. -/
def permis (vechi nou : Stare) : Bool :=
  nou == vechi || nou == .asteapta || (tranzitii vechi).contains nou

/-- Un drum de stări pe care l-a putut parcurge un nod, cel mai recent primul. Orice nod pornește din `asteapta`
(așa îl creează runner-ul), iar fiecare pas e o tranziție acceptată de `trece`. -/
inductive Drum : List Stare → Prop where
  | init : Drum [.asteapta]
  | pas {s t : Stare} {rest : List Stare} : Drum (s :: rest) → permis s t = true → Drum (t :: s :: rest)

/-- Singurele stări din care se poate ajunge în `aprobat`. -/
theorem inainte_de_aprobat (s : Stare) (h : permis s .aprobat = true) :
    s = .ruleaza ∨ s = .coordonare ∨ s = .aprobat := by
  cases s <;> simp_all [permis, tranzitii]

/-- Singurele stări din care se poate ajunge în `coordonare`. -/
theorem inainte_de_coordonare (s : Stare) (h : permis s .coordonare = true) :
    s = .ruleaza ∨ s = .coordonare := by
  cases s <;> simp_all [permis, tranzitii]

/-- Pe orice drum care se termină în `aprobat` sau în `coordonare`, nodul a trecut prin `ruleaza`. -/
theorem trecut_prin_ruleaza {l : List Stare} (h : Drum l) :
    (l.head? = some .aprobat ∨ l.head? = some .coordonare) → Stare.ruleaza ∈ l := by
  induction h with
  | init => intro hh; simp at hh
  | @pas s t rest hd hp ih =>
    intro hh
    simp only [List.head?_cons, Option.some.injEq] at hh
    rcases hh with rfl | rfl
    · rcases inainte_de_aprobat s hp with rfl | rfl | rfl
      · simp
      · exact List.mem_cons_of_mem _ (ih (Or.inr rfl))
      · exact List.mem_cons_of_mem _ (ih (Or.inl rfl))
    · rcases inainte_de_coordonare s hp with rfl | rfl
      · simp
      · exact List.mem_cons_of_mem _ (ih (Or.inr rfl))

/-- **Un nod nu ajunge `aprobat` fără să fi rulat:** pe orice drum acceptat de `trece`, starea `aprobat` e precedată
de `ruleaza`. -/
theorem aprobat_doar_dupa_ruleaza {rest : List Stare} (h : Drum (.aprobat :: rest)) : Stare.ruleaza ∈ rest := by
  have hm := trecut_prin_ruleaza h (Or.inl rfl)
  simp only [List.mem_cons] at hm
  rcases hm with h' | h'
  · cases h'
  · exact h'

/-- Tranzițiile care contează pentru siguranță sunt refuzate de `trece`. -/
theorem refuzate :
    permis .asteapta .aprobat = false ∧ permis .esuat .aprobat = false ∧ permis .blocat .ruleaza = false ∧
    permis .coordonare .ruleaza = false ∧ permis .aprobat .esuat = false ∧ permis .asteapta .coordonare = false := by
  decide

/-- Din orice stare se poate reveni în `asteapta` (reluare cu `resume`, reprogramare de către Meta-Agent). -/
theorem reluare_mereu_permisa (s : Stare) : permis s .asteapta = true := by
  cases s <;> rfl

end Superboris
