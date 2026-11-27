import Superboris.Tranzitii
import Superboris.Cvorum

/-!
# Ieșire pentru testul diferențial (tests/test_lean.py)

Evaluează modelul pe toate cazurile mici, iar testul compară rândurile cu `Rulare.trece` și `decizie_dependente` din
Python: demonstrațiile sunt despre funcțiile de aici, iar comparația arată că ele calculează exact ca runner-ul.
Nu face parte din biblioteca construită de `lake build` (ar tipări la fiecare build).
-/

open Superboris

def liste : Nat → List (List Stare)
  | 0 => [[]]
  | n + 1 => liste n ++ ((liste n).filter (·.length = n)).flatMap (fun l => Stare.toate.map (fun s => l ++ [s]))

def kTxt : Option Nat → String
  | none => "-"
  | some k => toString k

#eval do
  for s in Stare.toate do
    for t in Stare.toate do
      IO.println s!"P {s.nume} {t.nume} {permis s t}"
  for deps in liste 3 do
    for k in [none, some 0, some 1, some 2, some 3] do
      IO.println s!"D {",".intercalate (deps.map Stare.nume)} {kTxt k} {(decizie deps k).nume}"
