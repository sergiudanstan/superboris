import Base
import ./generat.bend as G

# Condiția din Rulare.trece pentru un nod existent și cele șase stări cunoscute.
def permis(+vechi: G.Stare, +nou: G.Stare) -> Bool:
  G.egale(vechi, nou) || G.asteapta(nou) || G.tranzitie(vechi, nou)

# Ordine stabilă: aprobat, asteapta, blocat, coordonare, esuat, ruleaza.
def rand(+s: G.Stare) -> List<Bool>:
  a b c d e f = permis(s, G.Aprobat{}) permis(s, G.Asteapta{}) permis(s, G.Blocat{})
    permis(s, G.Coordonare{}) permis(s, G.Esuat{}) permis(s, G.Ruleaza{})
  [a, b, c, d, e, f]
