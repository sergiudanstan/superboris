import Base
import ./LAWS.bend as Laws
import ./bend/generat.bend as G
import ./bend/tranzitii.bend as M

def Laws.tabel(s):
  match s:
    case G.Aprobat{}:
      {==}
    case G.Asteapta{}:
      {==}
    case G.Blocat{}:
      {==}
    case G.Coordonare{}:
      {==}
    case G.Esuat{}:
      {==}
    case G.Ruleaza{}:
      {==}

def Laws.reluare(s):
  match s:
    case G.Aprobat{}:
      {==}
    case G.Asteapta{}:
      {==}
    case G.Blocat{}:
      {==}
    case G.Coordonare{}:
      {==}
    case G.Esuat{}:
      {==}
    case G.Ruleaza{}:
      {==}

def Laws.identitate(s):
  match s:
    case G.Aprobat{}:
      {==}
    case G.Asteapta{}:
      {==}
    case G.Blocat{}:
      {==}
    case G.Coordonare{}:
      {==}
    case G.Esuat{}:
      {==}
    case G.Ruleaza{}:
      {==}

def Laws.inainte_de_aprobat(s):
  match s:
    case G.Aprobat{}:
      {==}
    case G.Asteapta{}:
      {==}
    case G.Blocat{}:
      {==}
    case G.Coordonare{}:
      {==}
    case G.Esuat{}:
      {==}
    case G.Ruleaza{}:
      {==}

def Laws.inainte_de_coordonare(s):
  match s:
    case G.Aprobat{}:
      {==}
    case G.Asteapta{}:
      {==}
    case G.Blocat{}:
      {==}
    case G.Coordonare{}:
      {==}
    case G.Esuat{}:
      {==}
    case G.Ruleaza{}:
      {==}

# Certificat direct: nici un constructor de rânduri greșit nu poate ascunde permis.
def tabel_direct(+s: G.Stare) ->
  {[M.permis(s, G.Aprobat{}), M.permis(s, G.Asteapta{}), M.permis(s, G.Blocat{}),
    M.permis(s, G.Coordonare{}), M.permis(s, G.Esuat{}), M.permis(s, G.Ruleaza{})] ==
    Laws.specificatie(s) : List<Bool>}:
  match s:
    case G.Aprobat{}:
      {==}
    case G.Asteapta{}:
      {==}
    case G.Blocat{}:
      {==}
    case G.Coordonare{}:
      {==}
    case G.Esuat{}:
      {==}
    case G.Ruleaza{}:
      {==}
