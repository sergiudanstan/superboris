-- GENERAT de lean/genereaza.py din graf/scripts/graf.py (`TRANZITII`, `PENDING`). Nu se editează de mână:
-- `python3 lean/genereaza.py` îl rescrie, iar tests/test_lean.py pică dacă rămâne în urma codului.

namespace Superboris

/-- Stările unui nod, ca în `stare.json`. -/
inductive Stare where
  | aprobat | asteapta | blocat | coordonare | esuat | ruleaza
  deriving DecidableEq, Repr

def Stare.nume : Stare → String
  | .aprobat => "aprobat"
  | .asteapta => "asteapta"
  | .blocat => "blocat"
  | .coordonare => "coordonare"
  | .esuat => "esuat"
  | .ruleaza => "ruleaza"

/-- Toate stările, pentru enumerări. -/
def Stare.toate : List Stare := [.aprobat, .asteapta, .blocat, .coordonare, .esuat, .ruleaza]

/-- `TRANZITII` din graf.py: unde se poate trece dintr-o stare (în afară de `asteapta`, permisă mereu). -/
def tranzitii : Stare → List Stare
  | .aprobat => []
  | .asteapta => [.blocat, .esuat, .ruleaza]
  | .blocat => []
  | .coordonare => [.aprobat, .esuat]
  | .esuat => []
  | .ruleaza => [.aprobat, .coordonare, .esuat]

/-- `PENDING` din graf.py: stările în care un nod nu s-a încheiat. -/
def pending : Stare → Bool
  | .aprobat => false
  | .asteapta => true
  | .blocat => false
  | .coordonare => true
  | .esuat => false
  | .ruleaza => true

end Superboris
