# GENERAT de python3 bend/genereaza.py din TRANZITII. Nu se editează manual.
import Base

type Stare is Data:
  Aprobat{}
  Asteapta{}
  Blocat{}
  Coordonare{}
  Esuat{}
  Ruleaza{}

def egale(a: Stare, b: Stare) -> Bool:
  match a b:
    case Aprobat{} Aprobat{}:
      True{}
    case Asteapta{} Asteapta{}:
      True{}
    case Blocat{} Blocat{}:
      True{}
    case Coordonare{} Coordonare{}:
      True{}
    case Esuat{} Esuat{}:
      True{}
    case Ruleaza{} Ruleaza{}:
      True{}
    case _ _:
      False{}

def asteapta(s: Stare) -> Bool:
  match s:
    case Asteapta{}:
      True{}
    case _:
      False{}

def tranzitie(vechi: Stare, nou: Stare) -> Bool:
  match vechi nou:
    case Asteapta{} Blocat{}:
      True{}
    case Asteapta{} Esuat{}:
      True{}
    case Asteapta{} Ruleaza{}:
      True{}
    case Coordonare{} Aprobat{}:
      True{}
    case Coordonare{} Esuat{}:
      True{}
    case Ruleaza{} Aprobat{}:
      True{}
    case Ruleaza{} Coordonare{}:
      True{}
    case Ruleaza{} Esuat{}:
      True{}
    case _ _:
      False{}
