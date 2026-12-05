# Specificația acceptată pentru primul model Bend. Nu se regenerează din Python.
# Schimbarea unei legi cere acordul omului; implementarea și dovezile se adaptează legilor.
import Base
import ./bend/generat.bend as G
import ./bend/tranzitii.bend as M

# Tabelul complet al lui permis, inclusiv identitatea și reluarea.
def specificatie(s: G.Stare) -> List<Bool>:
  match s:
    case G.Aprobat{}:
      [True{}, True{}, False{}, False{}, False{}, False{}]
    case G.Asteapta{}:
      [False{}, True{}, True{}, False{}, True{}, True{}]
    case G.Blocat{}:
      [False{}, True{}, True{}, False{}, False{}, False{}]
    case G.Coordonare{}:
      [True{}, True{}, False{}, True{}, True{}, False{}]
    case G.Esuat{}:
      [False{}, True{}, False{}, False{}, True{}, False{}]
    case G.Ruleaza{}:
      [True{}, True{}, False{}, True{}, True{}, True{}]

law tabel:
  for s: G.Stare
  {M.rand(s) == specificatie(s) : List<Bool>}

# Reluarea este permisă din orice stare.
law reluare:
  for s: G.Stare
  {M.permis(s, G.Asteapta{}) == True{} : Bool}

law identitate:
  for s: G.Stare
  {M.permis(s, s) == True{} : Bool}

# O intrare nouă în aprobat vine doar din ruleaza/coordonare; aprobat → aprobat e identitate.
law inainte_de_aprobat:
  for s: G.Stare
  {M.permis(s, G.Aprobat{}) ==
    (G.egale(s, G.Ruleaza{}) || G.egale(s, G.Coordonare{}) || G.egale(s, G.Aprobat{})) : Bool}

law inainte_de_coordonare:
  for s: G.Stare
  {M.permis(s, G.Coordonare{}) ==
    (G.egale(s, G.Ruleaza{}) || G.egale(s, G.Coordonare{})) : Bool}
