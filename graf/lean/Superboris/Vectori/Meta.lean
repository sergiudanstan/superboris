import Std.Data.HashMap
import Superboris.GardaMeta

/-
  Vectori de test pentru garda Meta: `lake exe vectori_meta > graf/lean/vectori/meta.json`.
  Planuri mici, acțiuni aleatoare și verdictul modelului (`motiveCuGarda`) plus rezultatul `aplica`.
  Generatorul pseudo-aleator (LCG pe 64 de biți) e scris aici: aceeași ieșire la fiecare rulare, pe orice mașină.
  Fișierul e mic (sub ~300 KB): chei scurte, valori implicite omise, iar din cazurile generate rămân cel mult
  `plafon` pe fiecare semnătură (forma acțiunilor + verdictul); înaintea lor vin cazurile de margine scrise de mână
  (contraexemplele și limitele din `GardaMeta.lean`).
  Codurile: nod `id` -> `n<id>`, agent `i` -> a `i`-a cheie sortată din `agenti.yaml`, tip `i` -> `ROLURI[i]`,
  căi `k` -> `f<k>`, `verificare k` -> `v<k>` (`0` = șirul gol), `fara_verificare k` -> `m<k>` (`0` = gol).
  Chei de nod: i=id t=tip g=agenti d=doar o=iesiri q=protejat v=verificare c=critic e=escaladare k=cvorum
  f=fara_verificare b=brief (omis dacă = id) m=max_iter n=depinde_de (omis dacă gol) in=intrari rs=resurse
  fo=formal mu=mutanti (prag în procente, căile din lista de mutanți devin f<k>.py).
  Acțiune: a=tip (r reia, m modifica, + adauga, / imparte, - sterge, s sablon, u rutare, c continua, ? necunoscută),
  x=nod țintă, N=noduri noi, ro=rol, T=tip rutare, O=ordine, plus cheile de nod pentru câmpuri.
  Brief sau regulă (`rg`) cu codul 9 = text cu date personale (`DP` în test); `pd` = rulare.permite_date_personale;
  `dr` = o regulă `sablon` s-ar scrie direct în graf/templates (max_reguli_meta neepuizat).
  Caz: am=aprobare_meta (doar dacă e false), pn=fără plan_autorizat, p=plan, x=agenti_autorizati în plus, l=lanțuri (lipsă = cele standard din `lant`), a=acțiuni,
  m=motive, r=rezultatul `aplica` (fără cheia `r` = respins; `r.n`/`r.l` lipsesc dacă nodurile/lanțurile nu s-au schimbat).
-/
open Superboris.GardaMeta

abbrev G := StateM UInt64

def next : G Nat := do
  let s ← get
  let s' := s * 6364136223846793005 + 1442695040888963407
  set s'
  return (s' >>> 33).toNat

def nat (n : Nat) : G Nat := do
  let r ← next
  return r % n

def pct (p : Nat) : G Bool := do
  return (← nat 100) < p

def pick (xs : List Nat) : G Nat := do
  let i ← nat (max 1 xs.length)
  return xs.getD i 0

def many {α : Type} : Nat → G α → G (List α)
  | 0, _ => pure []
  | k + 1, g => do
    let x ← g
    let r ← many k g
    return x :: r

/-- Listă de `0..maxN` elemente din `pool` (cu dubluri posibile: `["a","a"]` e un caz real). -/
def sample (pool : List Nat) (maxN : Nat) : G (List Nat) := do
  if pool.isEmpty then return []
  let k ← nat (maxN + 1)
  many k (pick pool)

/-- Cu probabilitatea `p`%: `some` valoare generată. -/
def maybe {α : Type} (p : Nat) (g : G α) : G (Option α) := do
  if (← pct p) then return some (← g) else return none

def agentiPool : List Nat := [0, 1, 2, 3, 4, 5]
def caiPool : List Nat := [1, 2, 3, 4]

def genNod (id : Nat) : G Nod := do
  let tip ← maybe 35 (nat 8)
  let agenti ← maybe 45 (do let l ← sample agentiPool 2; pure (if l.isEmpty then [0] else l))
  let doar ← pct 15
  let iesiri ← maybe 50 (sample caiPool 2)
  let protejat ← maybe 15 (sample caiPool 2)
  let verificare ← maybe 50 (nat 3)
  let critic ← maybe 25 (do pure (Int.ofNat (← nat 3)))
  let formal ← maybe 8 (pct 50)
  let escaladare ← maybe 25 (do pure (!(← pct 75)))
  let fv ← (do if (← pct 12) then pure (1 + (← nat 2)) else pure 0)
  let dep ← sample (List.range id |>.filter (· > 0)) 2
  let dep := dep.eraseDups
  -- un plan valid: `cvorum` între 1 și numărul dependențelor
  let cvorum ← (do if dep.isEmpty then pure none else maybe 30 (do pure (1 + (← nat dep.length))))
  return { id, tip, agenti, doar, iesiri, protejat, verificare, critic, formal, escaladare, cvorum, fv,
           brief := id, depinde_de := dep }

/-- Un nod nou (`adauga`/`imparte`): de multe ori fără risc (ieșiri sub `_graf/` = coduri ≥ 100, sau din plan; agenți
puțini; rar `planner`, `critic` 0 ori `fara_verificare`), ca să apară și nodurile noi libere, și cele cu risc. -/
def genNodNou (id : Nat) : G Nod := do
  let tip ← maybe 15 (nat 8)
  let agenti ← maybe 30 (do let l ← sample [0, 1, 2] 2; pure (if l.isEmpty then [0] else l))
  let iesiri ← maybe 55 (sample (caiPool ++ [100, 101, 100, 101, 200, 300]) 2)
  let critic ← maybe 15 (do pure (Int.ofNat (← nat 3)))
  let fv ← (do if (← pct 6) then pure 1 else pure 0)
  -- rar, o cheie în afara listei sigure (`verificare` e o comandă shell): nodul are risc
  let verificare ← maybe 6 (nat 3)
  let protejat ← maybe 4 (sample caiPool 1)
  let doar ← pct 3
  let escaladare ← maybe 3 (pct 50)
  let cvorum ← maybe 2 (do pure (1 + (← nat 2)))
  let formal ← maybe 3 (pct 50)
  return { id, tip, agenti, iesiri, critic, fv, verificare, protejat, doar, escaladare, cvorum, formal, brief := id }

/-- Valoare pentru un câmp de acțiune: de obicei copia valorii din plan (ca să existe și cazuri fără motiv),
uneori altceva, uneori `null`. -/
def campOpt {α : Type} (copie : Option α) (nou : G α) (pCopie : Nat := 45) : G (Option (Option α)) := do
  if (← pct 28) then
    if (← pct pCopie) then return some copie
    else if (← pct 12) then return some none
    else return some (some (← nou))
  else return none

def genCampuri (p : Nod) : G Campuri := do
  let tip ← campOpt p.tip (nat 8)
  let agenti ← campOpt p.agenti (sample agentiPool 3)
  let doar ← maybe 15 (pct 50)
  let iesiri ← campOpt p.iesiri (sample caiPool 2)
  let protejat ← campOpt p.protejat (sample caiPool 2)
  let verificare ← campOpt p.verificare (nat 4)
  let critic ← campOpt (some (criticiEfectivi p)) (do pure (Int.ofNat (← nat 4)))
  let formal ← maybe 10 (do if (← pct 80) then pure (some (← pct 60)) else pure none)
  let escaladare ← campOpt p.escaladare (pct 50)
  let cvorum ← campOpt p.cvorum (do pure (1 + (← nat 2)))
  let fv ← maybe 15 (do if (← pct 40) then pure p.fv else pure (← nat 3))
  let brief ← maybe 20 (do if (← pct 20) then pure 9 else nat 5)
  let max_iter ← campOpt p.max_iter (nat 5)
  let depinde_de ← maybe 18 (do if (← pct 40) then pure (p.depinde_de ++ (← sample [3, 4] 1)).eraseDups
                                else if (← pct 40) then pure p.depinde_de else sample [1, 2, 3, 4] 2)
  return { tip, agenti, doar, iesiri, protejat, verificare, critic, formal, escaladare, cvorum, fv, brief, max_iter, depinde_de }

def genActiune (plan : List Nod) : G Actiune := do
  let k ← nat 100
  let ids := plan.map (·.id)
  let x ← do if (← pct 92) then pick ids else pure 9
  let p := (plan.find? (·.id == x)).getD { id := x }
  if k < 26 then return .reia x (← genCampuri p)
  else if k < 42 then return .modifica x (← genCampuri p)
  else if k < 50 then
    let n ← nat 2
    return .adauga (← many (1 + n) (do genNodNou (← pick [1, 2, 5, 6, 7, 5, 6, 7, 1001, 1002, 1005, 1006, 2005])))
  else if k < 58 then
    return .imparte x (← many (← nat 3) (do genNodNou (← pick [5, 6, 7]))) (← genCampuri p)
  else if k < 65 then return .sterge x
  else if k < 69 then return .sablon (← nat 5) (← pick [0, 1, 2, 9])
  else if k < 85 then return .rutare (← nat 9) (← sample agentiPool 3)
  else if k < 97 then return .continua
  else return .necunoscuta

/-- Configurația unui caz: lanțurile `agenti.yaml` din test sunt `[0, 1, 2]`; brief-ul cu codul 9 conține date
personale, în afară de cazul când rularea are `permite_date_personale`. -/
def lantCfg : Nat → List Nat := fun t => if t < 8 then [0, 1, 2] else []

def cfgPara (permite : Bool) : Cfg := { lanes := lantCfg, rf := fun b => !permite && b == 9 }

def lantStd : List (List Nat) := (List.range 8).map fun _ => [0, 1, 2]

structure Caz where
  permite : Bool := false
  direct : Bool := false
  aprobareMeta : Bool
  planNone : Bool
  plan : List Nod
  extra : List Nat
  lant : List (List Nat)
  actiuni : List Actiune

def genCaz : G Caz := do
  let n ← (do pure (2 + (← nat 2)))
  let plan ← (List.range n).mapM (fun i => genNod (i + 1))
  let extra ← (do if (← pct 20) then sample agentiPool 2 else pure [])
  let lant ← (do if (← pct 60) then pure lantStd else many 8 (do let l ← sample agentiPool 3; pure (if l.isEmpty then [0] else l)))
  let na ← (do pure (1 + (← nat 2)))
  let actiuni ← many na (genActiune plan)
  let aprobareMeta ← pct 85
  let planNone ← pct 3
  let permite ← pct 8
  let direct ← pct 30
  return { permite, direct, aprobareMeta, planNone, plan, extra, lant, actiuni }

/-! ## Cazuri de margine (scrise de mână) -/

def nX : Nod := { id := 1, agenti := some [1], iesiri := some [1], verificare := some 1 }
def nY : Nod := { id := 2, agenti := some [2], iesiri := some [2], verificare := some 2, depinde_de := [1] }
def mk (a : List Actiune) (plan : List Nod := [nX, nY]) (extra : List Nat := []) (am : Bool := true)
    (pn : Bool := false) : Caz :=
  { aprobareMeta := am, planNone := pn, plan, extra, lant := lantStd, actiuni := a }

def margini : List Caz := [
  mk [.reia 1 {}],                                                     -- reia fără câmpuri: liber
  mk [.modifica 1 { brief := some 4, max_iter := some (some 3), intrari := some [1], resurse := some [2] }],
  mk [.reia 1 {}] [{ nX with escaladare := some false }, nY],          -- reia pe escaladare:false: cere
  mk [.reia 1 { escaladare := some (some false) }] [{ nX with escaladare := some false }, nY],
  mk [.sterge 1, .adauga [{ id := 1, agenti := some [3] }]] [nX],      -- sterge + adauga același id: cere
  mk [.sterge 2],                                                      -- sterge: liber
  mk [.rutare 1 [3, 4]],                                               -- agenți din afara planului: cere
  mk [.rutare 1 [1, 2]],                                               -- agenți din plan: liber
  mk [.rutare 1 []],                                                   -- ordine gol: cfg (= lanțul curent): liber
  mk [.rutare 1 [0]],                                                  -- scoate agenți din lanț: cere
  mk [.rutare 1 [2, 1, 0]],                                            -- reordonare: liber
  mk [.rutare 1 [0, 1, 2, 3]],                                         -- adaugă un agent neautorizat: cere (noi)
  mk [.rutare 1 [1, 3]],                                               -- scoate și adaugă
  { mk [.rutare 3 []] with lant := (List.range 8).map fun _ => [0, 1] },   -- revenire la cfg: agentul 2 nou și neautorizat
  { mk [.rutare 3 []] with lant := (List.range 8).map fun _ => [0, 1, 2, 5] },   -- cfg nu include lanțul curent: scoate
  { mk [.rutare 6 [0, 1]] with lant := (List.range 8).map fun _ => [0, 1, 2] },
  mk [.rutare 8 [1]],                                                  -- tip de rutare invalid
  mk [.imparte 1 [{ id := 3 }] {}],                                    -- imparte cu un nod nou fără risc: liber
  mk [.imparte 1 [{ id := 3, agenti := some [3] }] {}],                -- agent neautorizat: cere
  mk [.imparte 1 [{ id := 3, iesiri := some [1] }] {}],                -- ieșirile nodului împărțit: liber
  mk [.imparte 1 [{ id := 3, iesiri := some [2] }] {}],                -- ale altui nod: cere
  mk [.imparte 1 [{ id := 3, iesiri := some [100, 1] }] {}],           -- în dosarul propriu și ale nodului: liber
  mk [.adauga [{ id := 3, iesiri := some [2, 1] }]],                   -- adauga: nici ieșirile din plan: cere
  mk [.adauga [{ id := 3, iesiri := some [100, 101] }]],               -- în dosarul propriu: liber
  mk [.adauga [{ id := 3, iesiri := some [200] }]],                    -- altă cale din _graf/ (stare.json…): cere
  mk [.adauga [{ id := 3, verificare := some 1 }]],                    -- verificare (shell): cere
  mk [.adauga [{ id := 3, verificare := some 0 }]],
  mk [.adauga [{ id := 3, protejat := some [1] }]],
  mk [.adauga [{ id := 3, doar := true }]],
  mk [.adauga [{ id := 3, escaladare := some false }]],
  mk [.adauga [{ id := 3, cvorum := some 1 }]],
  mk [.adauga [{ id := 3, formal := some true }]],
  mk [.adauga [{ id := 3, mutanti := some .oprit }]],
  mk [.adauga [{ id := 3, iesiri := some [100] }], .reia 3 { verificare := some (some 1) }],   -- apoi verificare: cere
  mk [.adauga [{ id := 3, iesiri := some [3] }]],                      -- ieșire nouă: cere
  mk [.adauga [{ id := 3, agenti := some [1, 2] }]],                   -- agenți autorizați: liber
  mk [.adauga [{ id := 3, agenti := some [4] }]] [nX, nY] [4],         -- agent autorizat anterior (extra): liber
  mk [.adauga [{ id := 3, agenti := some [4] }]],                      -- agent neautorizat: cere
  mk [.adauga [{ id := 3, tip := some 4 }]],                           -- planner: cere
  mk [.adauga [{ id := 3, tip := some 1 }]],                           -- alt tip: liber
  mk [.adauga [{ id := 3, critic := some 0 }]],                        -- critic 0 explicit: cere
  mk [.adauga [{ id := 3, critic := some 2 }]],                        -- critic pozitiv: liber
  mk [.adauga [{ id := 3, fv := 1 }]],                                 -- fara_verificare: cere
  mk [.adauga [{ id := 3 }, { id := 4, tip := some 4 }, { id := 5 }]],  -- doar cel cu risc cere
  mk [.adauga [{ id := 1 }]],                                          -- id din plan: cere
  mk [.adauga [{ id := 1001 }]],                                       -- N1 ~ n1 la casefold: cere
  mk [.adauga [{ id := 1005 }]],                                       -- N5: fără coliziune: liber
  mk [.adauga [{ id := 2005 }]],                                       -- id rezervat (_n…): cere
  mk [.adauga [{ id := 5 }, { id := 1005 }]],                          -- coliziune în aceeași acțiune: aplica refuză
  mk [.adauga [{ id := 3, tip := some 1 }]],                           -- cod: cere (formal implicit)
  mk [.adauga [{ id := 3, tip := some 0 }, { id := 4, tip := some 2 }]],
  mk [.adauga [{ id := 3, iesiri := some [300] }]],                    -- cale cu backslash: cere
  mk [.reia 1 { formal := some (some true) }],                         -- formal activat: cere
  mk [.reia 1 { formal := some (some true) }] [{ nX with formal := some true }, nY],   -- deja activ: liber
  mk [.reia 1 { formal := some (some false) }],
  mk [.reia 1 { brief := some 3 }] [{ nX with escaladare := some false }, nY],   -- brief nou pe escaladare:false: liber
  mk [.reia 1 { escaladare := some (some true) }] [{ nX with escaladare := some false }, nY],  -- repornește: cere
  mk [.reia 2 {}, .sterge 2],                                          -- reia + sterge: atomic, nodul dispare
  mk [.adauga [{ id := 3 }], .reia 3 { brief := some 2 }],             -- reia pe un nod adăugat în aceeași intervenție
  mk [.adauga [{ id := 3 }], .sterge 3],
  mk [.reia 1 { agenti := some none }],                                -- null în loc de listă
  mk [.reia 1 { iesiri := some none }],
  mk [.reia 1 { protejat := some none }],
  mk [.reia 1 { tip := some none }],                                   -- tip null
  mk [.reia 1 { depinde_de := some [2] }, .reia 2 { depinde_de := some [1] }],   -- ciclu
  mk [.reia 1 { depinde_de := some [7] }],                             -- dependență inexistentă
  mk [.reia 2 { cvorum := some (some 2) }],                            -- cvorum peste numărul dependențelor
  mk [.reia 2 { brief := some 9 }],                                    -- brief cu date personale: refuzat
  mk [.adauga [{ id := 3, brief := 9 }]],
  mk [.imparte 1 [{ id := 3, brief := 9 }] {}],
  { mk [.reia 2 { brief := some 9 }] with permite := true },           -- permis: se aplică
  mk [.sterge 2],                                                      -- nod din plan: cere
  mk [.sterge 1],
  mk [.sterge 7],                                                      -- nod inexistent
  mk [.adauga [{ id := 3 }], .sterge 3],                               -- adăugat și șters: doar `adauga` cere
  mk [.sterge 2, .adauga [{ id := 2 }]],                               -- șters și readăugat: cere ambele
  mk [.sterge 1, .sterge 2],
  { mk [.sablon 1 5] with direct := true },                            -- scriere directă: cere
  mk [.sablon 1 5],                                                    -- doar propunere: liber
  { mk [.sablon 2 0] with direct := true },                            -- regulă goală: liber
  { mk [.sablon 7 5] with direct := true },                            -- rol invalid
  mk [.sablon 1 9],                                                    -- regulă cu date personale: refuzat
  { mk [.sablon 1 9] with permite := true },
  { mk [.sablon 0 3, .sablon 3 4] with direct := true },
  mk [.imparte 1 [] { agenti := some (some [2]) }],                    -- imparte fără noduri
  mk [.adauga []],
  mk [.modifica 2 { agenti := some (some [1]) }],                      -- garda globală pe agenți: liber
  mk [.reia 2 { agenti := some (some [3]) }] [nX, nY] [3],             -- agent autorizat anterior (extra)
  mk [.reia 2 { agenti := some (some [3]) }],                          -- același agent, neautorizat: cere
  mk [.reia 1 { depinde_de := some [] }],                              -- x n-are dependențe: liber
  mk [.reia 2 { depinde_de := some [] }],                              -- scoase: cere
  mk [.reia 2 { depinde_de := some [1, 3] }],                          -- adăugate: liber
  mk [.reia 2 { depinde_de := some [3] }],                             -- una scoasă, una adăugată: cere
  mk [.reia 1 { critic := some none }],                                -- critic neconvertibil
  mk [.reia 1 { critic := some (some 0), escaladare := some (some true) }],
  mk [.reia 1 { critic := some (some 1) }] [{ nX with tip := some 4, critic := some 2 }],
  mk [.reia 1 { critic := some (some 2) }] [{ nX with tip := some 4, critic := some 3 }],
  mk [.reia 1 { formal := some (some false), mutanti := some (some .oprit) }]
    [{ nX with formal := some true, mutanti := some (.configurat 80 40 [1, 2]) }],
  mk [.modifica 1 { formal := some none }] [{ nX with formal := some true }],
  mk [.reia 1 { mutanti := some (some (.configurat 50 40 [1, 2])) }]
    [{ nX with mutanti := some (.configurat 80 40 [1, 2]) }],
  mk [.reia 1 { mutanti := some (some (.configurat 80 20 [1, 2])) }]
    [{ nX with mutanti := some (.configurat 80 40 [1, 2]) }],
  mk [.reia 1 { mutanti := some (some (.configurat 80 40 [2])) }]
    [{ nX with mutanti := some (.configurat 80 40 [1, 2]) }],
  mk [.reia 1 { mutanti := some (some (.configurat 80 40 [])) }]
    [{ nX with mutanti := some (.configurat 80 40 [1, 2]) }],
  mk [.reia 1 { mutanti := some (some (.configurat 90 40 [1, 2, 3])) }]
    [{ nX with mutanti := some (.configurat 80 40 [1, 2]) }],
  mk [.reia 1 { doar := some false }] [{ nX with doar := true }, nY],  -- doar scos
  mk [.reia 1 { fv := some 2 }],                                       -- fara_verificare nou
  mk [.reia 1 { cvorum := some (some 1) }],
  mk [.reia 1 { tip := some (some 2), iesiri := some (some [9]), protejat := some none, verificare := some (some 0) }],
  mk [.reia 9 { tip := some (some 2) }],                               -- nod inexistent
  mk [.sablon 1 2, .sablon 7 2, .continua, .necunoscuta],
  mk [.imparte 1 [{ id := 3 }] {}, .rutare 2 [5]] [nX, nY] [] false,   -- garda oprită (auto)
  mk [.adauga [{ id := 5 }]] [nX, nY] [] true true                     -- fără plan autorizat
]

/-! ## JSON scris de mână -/

def jstr (s : String) : String := "\"" ++ s ++ "\""
def jlist (xs : List String) : String := "[" ++ String.intercalate "," xs ++ "]"
def jobj (kv : List (String × String)) : String :=
  "{" ++ String.intercalate "," (kv.map fun (k, v) => jstr k ++ ":" ++ v) ++ "}"
def jnats (l : List Nat) : String := jlist (l.map toString)
def jbool (b : Bool) : String := if b then "true" else "false"

def mutantiJson : Mutanti → String
  | .oprit => "false"
  | .configurat prag maxim fisiere =>
      jobj [("prag", toString prag), ("max", toString maxim), ("fisiere", jnats fisiere)]

/-- Câmp `Option (Option α)` de acțiune: lipsă -> nimic, `some none` -> `null`. -/
def kv2 {α : Type} (k : String) (v : Option (Option α)) (f : α → String) : List (String × String) :=
  match v with
  | none => []
  | some none => [(k, "null")]
  | some (some x) => [(k, f x)]

def kv1 {α : Type} (k : String) (v : Option α) (f : α → String) : List (String × String) :=
  match v with
  | none => []
  | some x => [(k, f x)]

def nodJson (n : Nod) : String :=
  jobj ([("i", toString n.id)]
    ++ kv1 "t" n.tip toString ++ kv1 "g" n.agenti jnats
    ++ (if n.doar then [("d", "true")] else [])
    ++ kv1 "o" n.iesiri jnats ++ kv1 "q" n.protejat jnats
    ++ kv1 "v" n.verificare toString ++ kv1 "c" n.critic toString
    ++ kv1 "fo" n.formal jbool ++ kv1 "mu" n.mutanti mutantiJson
    ++ kv1 "e" n.escaladare jbool ++ kv1 "k" n.cvorum toString
    ++ (if n.fv = 0 then [] else [("f", toString n.fv)])
    ++ (if n.brief = n.id then [] else [("b", toString n.brief)]) ++ kv1 "m" n.max_iter toString
    ++ (if n.intrari.isEmpty then [] else [("in", jnats n.intrari)])
    ++ (if n.resurse.isEmpty then [] else [("rs", jnats n.resurse)])
    ++ (if n.depinde_de.isEmpty then [] else [("n", jnats n.depinde_de)]))

def campuriJson (c : Campuri) : List (String × String) :=
  kv2 "t" c.tip toString ++ kv2 "g" c.agenti jnats ++ kv1 "d" c.doar jbool
  ++ kv2 "o" c.iesiri jnats ++ kv2 "q" c.protejat jnats ++ kv2 "v" c.verificare toString
  ++ kv2 "c" c.critic toString ++ kv2 "e" c.escaladare jbool ++ kv2 "k" c.cvorum toString
  ++ kv2 "fo" c.formal jbool ++ kv2 "mu" c.mutanti mutantiJson
  ++ kv1 "f" c.fv toString ++ kv1 "b" c.brief toString ++ kv2 "m" c.max_iter toString
  ++ kv1 "in" c.intrari jnats ++ kv1 "rs" c.resurse jnats ++ kv1 "n" c.depinde_de jnats

def actiuneJson : Actiune → String
  | .reia x c => jobj ([("a", jstr "r"), ("x", toString x)] ++ campuriJson c)
  | .modifica x c => jobj ([("a", jstr "m"), ("x", toString x)] ++ campuriJson c)
  | .adauga ns => jobj [("a", jstr "+"), ("N", jlist (ns.map nodJson))]
  | .imparte x ns c =>
      jobj ([("a", jstr "/"), ("x", toString x)] ++ (if ns.isEmpty then [] else [("N", jlist (ns.map nodJson))])
        ++ campuriJson c)
  | .sterge x => jobj [("a", jstr "-"), ("x", toString x)]
  | .sablon r g => jobj [("a", jstr "s"), ("ro", toString r), ("rg", toString g)]
  | .rutare t o => jobj [("a", jstr "u"), ("T", toString t), ("O", jnats o)]
  | .continua => jobj [("a", jstr "c")]
  | .necunoscuta => jobj [("a", jstr "?")]

/-- Forma unei acțiuni: tipul și cheile prezente (fără valori și id-uri), pentru deduplicare. -/
def actiuneForma : Actiune → String
  | .reia x c => "r" ++ (if x > 4 then "!" else "") ++ String.intercalate "" ((campuriJson c).map (·.1))
  | .modifica x c => "m" ++ (if x > 4 then "!" else "") ++ String.intercalate "" ((campuriJson c).map (·.1))
  | .adauga ns => s!"+{ns.length}"
  | .imparte x ns c => s!"/{ns.length}" ++ (if x > 4 then "!" else "") ++ String.intercalate "" ((campuriJson c).map (·.1))
  | .sterge _ => "-"
  | .sablon r g => s!"s{if r < 4 then 0 else 1}{if g == 0 then 0 else if g == 9 then 2 else 1}"
  | .rutare t o => s!"u{if t < 8 then 0 else 1}{o.length}"
  | .continua => "c"
  | .necunoscuta => "?"

def campNume : Camp → String
  | .iesiri => "iesiri" | .protejat => "protejat" | .verificare => "verificare" | .tip => "tip" | .cvorum => "cvorum"

def motivJson : Motiv → String
  | .nodNou i => jstr s!"nod:{i}"
  | .camp x c => jstr s!"camp:{x}:{campNume c}"
  | .agentiNoi x l => jstr s!"agenti:{x}:{String.intercalate "," (l.map toString)}"
  | .criticScazut x => jstr s!"critic:{x}"
  | .formalDezactivat x => jstr s!"formal:{x}"
  | .formalActivat x => jstr s!"formal+:{x}"
  | .mutantiSlabiti x => jstr s!"mutanti:{x}"
  | .faraVerificare x => jstr s!"fv:{x}"
  | .doarScos x => jstr s!"doar:{x}"
  | .escaladareRepornita x => jstr s!"esc:{x}"
  | .depScoase x => jstr s!"dep:{x}"
  | .rutareScoase t l => jstr s!"rutarescos:{t}:{String.intercalate "," (l.map toString)}"
  | .stergeNod x => jstr s!"sterge:{x}"
  | .sablonDirect r => jstr s!"sablon:{min r 4}"
  | .rutare t l => jstr s!"rutare:{t}:{String.intercalate "," (l.map toString)}"

def motivForma : Motiv → String
  | .nodNou _ => "nod" | .camp _ c => "camp" ++ campNume c | .agentiNoi _ _ => "agenti" | .criticScazut _ => "critic"
  | .formalDezactivat _ => "formal" | .formalActivat _ => "formal+" | .mutantiSlabiti _ => "mutanti"
  | .faraVerificare _ => "fv" | .doarScos _ => "doar" | .escaladareRepornita _ => "esc" | .depScoase _ => "dep" | .rutareScoase _ _ => "rutarescos" | .stergeNod _ => "sterge" | .sablonDirect _ => "sablon"
  | .rutare _ _ => "rutare"

def lantFn (l : List (List Nat)) : Nat → List Nat := fun t => l.getD t []

/-- JSON-ul cazului și semnătura lui (forma acțiunilor + verdictul modelului). -/
def cazRez (c : Caz) : String × String :=
  let S : Stare := { noduri := c.plan, lant := lantFn c.lant }
  let P : PlanAutorizat := { noduri := c.plan, direct := c.direct, agentiExtra := c.extra, iesiriExtra := [], cfgLanes := lantCfg, lanes := fun _ => [] }
  let motive := motiveCuGarda c.aprobareMeta (if c.planNone then none else some P) S.lant c.actiuni
  let ap := aplica (cfgPara c.permite) S c.actiuni
  let rez := match ap with
    | none => []
    | some S' =>
      let lantNou := (List.range 8).map fun t => S'.lant t
      [("r", jobj ((if S'.noduri == c.plan then [] else [("n", jlist (S'.noduri.map nodJson))])
        ++ (if lantNou == c.lant then [] else [("l", jlist (lantNou.map jnats))])))]
  let json := jobj ((if c.aprobareMeta then [] else [("am", "false")]) ++ (if c.planNone then [("pn", "true")] else []) ++ (if c.permite then [("pd", "true")] else []) ++ (if c.direct then [("dr", "true")] else [])
    ++ [("p", jlist (c.plan.map nodJson))] ++ (if c.extra.isEmpty then [] else [("x", jnats c.extra)])
    ++ (if c.lant == lantStd then [] else [("l", jlist (c.lant.map jnats))])
    ++ [("a", jlist (c.actiuni.map actiuneJson)),
        ("m", jlist (motive.map motivJson))] ++ rez)
  let semn := String.intercalate "|" (c.actiuni.map actiuneForma) ++ "=>" ++ String.intercalate "," (motive.map motivForma)
    ++ (if ap.isNone then "!" else "") ++ (if c.aprobareMeta then "" else "A") ++ (if c.planNone then "P" else "")
    ++ (if c.extra.isEmpty then "" else "X") ++ (if c.direct then "D" else "") ++ (if c.permite then "Q" else "")
  (json, semn)

/-- `rulare.aprobare_meta`: toate combinațiile (cheie lipsă / true / false / nebooleană) x `aprobare`. -/
def citireJson : List String :=
  let r : List (String × Option Val) :=
    [("absent", none), ("true", some (.bool true)), ("false", some (.bool false)), ("alt", some .alt)]
  (r.flatMap fun (nume, v) => [false, true].map fun ap =>
    jobj [("cheie", jstr nume), ("aprobare", jbool ap),
          ("rezultat", match citesteAprobareMeta v ap with | none => "null" | some b => jbool b)])

def reluariJson : List String :=
  let noduri : List Nod := [{id := 1}, {id := 2, depinde_de := [1]}, {id := 3, depinde_de := [2]}, {id := 4}]
  let cazuri : List (List Nat × List Nat × Nat) := [([3, 4], [], 0), ([], [3], 0), ([], [3], 3), ([2, 3], [4], 0)]
  cazuri.map fun (aprobate, active, coordonator) =>
    jobj [("n", jlist (noduri.map nodJson)), ("aprobate", jnats aprobate),
      ("active", jnats active), ("coordonator", toString coordonator),
      ("invalideaza", (invalidareReluare noduri [1] aprobate active coordonator).elim "null" jnats)]

def stergeriJson : List String :=
  ([none, some 1, some 2] : List (Option Nat)).map fun curenta =>
    jobj [("curenta", curenta.elim "null" toString), ("pastreaza", jbool (pastreazaStergerea 1 curenta))]

/-- Câte cazuri se generează și câte rămân (cel puțin) după deduplicare și subțiere. -/
def nrGenerate : Nat := 60000
def tinta : Nat := 975

def main : IO Unit := do
  let (generate, _) := (many nrGenerate genCaz).run 20261127
  -- pe fiecare semnătură rămâne cazul cel mai scurt
  let mut cel : Std.HashMap String (Nat × String) := {}
  let mut idx := 0
  for c in generate do
    let (j, semn) := cazRez c
    match cel.get? semn with
    | some (_, v) => if j.length < v.length then cel := cel.insert semn (idx, j)
    | none => cel := cel.insert semn (idx, j)
    idx := idx + 1
  let sortate := (cel.toArray.map (·.2)).qsort (fun a b => a.1 < b.1)
  let pas := max 1 (sortate.size / tinta)
  let mut pastrate : Array String := #[]
  for c in margini do
    pastrate := pastrate.push (cazRez c).1
  let mut k := 0
  for (_, j) in sortate do
    if k % pas == 0 then pastrate := pastrate.push j
    k := k + 1
  IO.println (jobj [("generator", jstr "lcg64/20261127"), ("lant", jlist (lantStd.map jnats)),
                    ("citire", jlist citireJson), ("reluari", jlist reluariJson),
                    ("stergeri", jlist stergeriJson), ("cazuri", jlist pastrate.toList)])
