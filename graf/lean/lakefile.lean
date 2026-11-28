import Lake
open Lake DSL

-- Modelele formale ale gărzilor din graf.py (v0.2.36) și generatoarele de vectori de test.
-- Doar Lean core (fără Mathlib), ca proiectul să se construiască offline, în câteva secunde.
package superboris where
  leanOptions := #[⟨`autoImplicit, false⟩]

@[default_target]
lean_lib Superboris

lean_exe vectori_date where
  root := `Superboris.Vectori.Date

lean_exe vectori_meta where
  root := `Superboris.Vectori.Meta

lean_exe vectori_graf where
  root := `Superboris.Vectori.Graf

-- Axiomele fiecărei teoreme din Superboris.* (doar propext, Classical.choice, Quot.sound sunt admise).
lean_exe axiome where
  root := `Superboris.Vectori.Axiome
  supportInterpreter := true
