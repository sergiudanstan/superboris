/-
  Garda de aprobare a schimbărilor Meta-Agentului (graf/scripts/graf.py, v0.2.36).

  Modelul urmează funcțiile Python:
    * `Rulare.actiuni_peste_plan`      -> `motive` / `motiveActiune`
    * `Rulare.aplica_meta`              -> `aplica`
    * `Rulare.critici_efectivi`         -> `criticiEfectivi`
    * `Rulare.rezolva_meta_asteptata`,
      `autorizeaza_fragmente`,
      `adauga_graf_nou` (`autorizeaza`) -> `actualizeazaPlan` / `aproba`
    * `rulare.aprobare_meta`            -> `citesteAprobareMeta`
  Lângă fiecare caz stă linia Python corespunzătoare (comentariu `py:`).

  Simplificări (nu schimbă verdictul gărzii; detalii în raportul livrării):
    * ID-urile, agenții, căile și textele sunt `Nat` (coduri); `0` e șirul gol / lipsa unde Python le tratează la fel;
    * nodurile plannerului încă neaprobate (`fragmente_de_autorizat`) nu apar: invariantul le exclude;
    * `aplica` modelează erorile de formă (nod inexistent, `null` în liste, `tip` necunoscut, ciclu, dependențe
      inexistente, `cvorum`, brief cu date personale) și atomicitatea (`none` = nimic nu se schimbă); nu modelează
      `status` (proiecția pentru reluare este în `invalidareReluare`) și `siguranta_perechi` (regula 2): le acceptă, deci teoremele sunt mai tari decât codul (cod ⊆ model);
    * ordinea agenților dintr-un `agenti`/lanț nu contează pentru gardă (se compară ca mulțimi).
    * pentru formal și mutanți sunt modelate configurările explicite. Activarea implicită în funcție de
      fișiere și configurația rulării se testează în Python. Pragurile din model sunt procente întregi.

  Teoreme (demonstrate complet; singurele axiome sunt cele standard ale nucleului Lean):
    * `neescaladare`, `neescaladare_secventa`: fără motive, autoritatea nu crește (un pas / orice secvență);
    * `aprobare_restabileste`: după aprobarea umană, `C' ⊑ P'` (fără ipoteze despre agenți: `agentiExtra` doar crește);
    * `refuz_neschimbat`, `aprobare_esuata_neschimbata`;
    * `oprita_nu_cere`, `fara_plan_nu_cere`, `auto_garda_oprita`, `aprobare_meta_explicita`, `aprobare_meta_nebooleana`;
    * `reia_fara_campuri`, `modifica_fara_campuri`, `adauga_cu_risc_cere`, `adauga_fara_risc_liber`, `continua_sablon_sterge_libere`;
    * `brief_refuzat_reia`, `brief_refuzat_nod_nou`, `null_in_lista_refuzat`: brief cu date personale și `null` în liste refuză;
    * `campuri_libere_nu_cer`; `reia_escaladare_true_cere` (escaladarea se cere doar când acțiunea o repornește);
    * `dependente_adaugate_libere`; autoritatea include și „dependențele din C ⊇ cele din P” (`nodIncl`);
    * contraexemple și limite la sfârșit (`example`, `reia_escaladare_false_cere`).
  Legătura model <-> cod: doar `graf/tests/test_lean_meta.py` (vectori din `lake exe vectori_meta`).
-/
namespace Superboris.GardaMeta

/-! ## Planul, nodurile și acțiunile -/

inductive Mutanti where
  | oprit
  | configurat (prag : Int) (maxim : Int) (fisiere : List Nat)
  deriving DecidableEq, Repr

/-- Un nod, cu câmpurile din `CAMPURI_NOD`. `tip`: indexul în `ROLURI`
(mecanic 0, cod 1, continut 2, critic 3, planner 4, judecata 5, meta 6, analiza 7). -/
structure Nod where
  id : Nat
  tip : Option Nat := none
  agenti : Option (List Nat) := none
  doar : Bool := false
  iesiri : Option (List Nat) := none
  protejat : Option (List Nat) := none
  /-- `0` = șirul gol (fals în Python) -/
  verificare : Option Nat := none
  critic : Option Int := none
  formal : Option Bool := none
  mutanti : Option Mutanti := none
  /-- `some false` = `escaladare: false` -/
  escaladare : Option Bool := none
  cvorum : Option Nat := none
  /-- `fara_verificare`; `0` = lipsă sau șir gol -/
  fv : Nat := 0
  brief : Nat := 1
  max_iter : Option Nat := none
  intrari : List Nat := []
  resurse : List Nat := []
  depinde_de : List Nat := []
  deriving DecidableEq, Repr

/-- Câmpurile unei acțiuni (`campuri = {c: a[c] for c in CAMPURI if c in a}`). `Option (Option α)`:
exteriorul = „cheia e în acțiune”, interiorul = valoarea (`null` = `none`). -/
structure Campuri where
  tip : Option (Option Nat) := none
  agenti : Option (Option (List Nat)) := none
  /-- `null` e fals în Python, deci `some false` -/
  doar : Option Bool := none
  iesiri : Option (Option (List Nat)) := none
  protejat : Option (Option (List Nat)) := none
  verificare : Option (Option Nat) := none
  /-- interiorul `none` = valoare care nu se poate converti în întreg (`int(...)` aruncă: `nou = -1`) -/
  critic : Option (Option Int) := none
  formal : Option (Option Bool) := none
  mutanti : Option (Option Mutanti) := none
  escaladare : Option (Option Bool) := none
  cvorum : Option (Option Nat) := none
  fv : Option Nat := none
  brief : Option Nat := none
  max_iter : Option (Option Nat) := none
  intrari : Option (List Nat) := none
  resurse : Option (List Nat) := none
  depinde_de : Option (List Nat) := none
  deriving Repr

inductive Actiune where
  /-- `reia` și `modifica` au același efect asupra planului și aceeași gardă -/
  | reia (x : Nat) (c : Campuri)
  | modifica (x : Nat) (c : Campuri)
  | adauga (noduri : List Nod)
  | imparte (x : Nat) (noduri : List Nod) (c : Campuri)
  | sterge (x : Nat)
  /-- `rol`: 0..3 = builder/critic/planner/analist, altfel eroare; `regula`: codul textului (0 = gol) -/
  | sablon (rol : Nat) (regula : Nat)
  | rutare (tip : Nat) (ordine : List Nat)
  | continua
  /-- `actiune` necunoscută: `ValueError` -/
  | necunoscuta
  deriving Repr

/-- Starea citită de gardă: nodurile curente și lanțurile curente (`self.lant({}, tip)` ca mulțime). -/
structure Stare where
  noduri : List Nod
  lant : Nat → List Nat

/-- Planul autorizat (`stare["plan_autorizat"]`). `lanes` NU există în Python: e fantoma „lanțurile de la ultima
aprobare” (config + rutările aprobate): lanțul curent nu iese din ea (agenți) și o conține (nu se micșorează). -/
structure PlanAutorizat where
  noduri : List Nod
  /-- py: `len(stare["reguli_meta"]) < max_reguli_meta`: o regulă `sablon` s-ar scrie direct în graf/templates -/
  direct : Bool := false
  /-- py: `stare["agenti_autorizati"]`: agenții autorizați anterior, o mulțime care doar crește -/
  agentiExtra : List Nat := []
  /-- fantomă (ca `lanes`; nu există în Python): ieșirile autorizate anterior, ca `agentiExtra`: o mulțime care doar
  crește (un nod nou fără risc își păstrează ieșirile autorizate chiar dacă o aprobare schimbă nodul planului) -/
  iesiriExtra : List Nat := []
  /-- py: `self.cfg["rutare"]` (lanțurile din `agenti.yaml`); un `rutare` cu `ordine` gol readuce acest lanț -/
  cfgLanes : Nat → List Nat := fun _ => []
  lanes : Nat → List Nat

/-! ## Garda: `actiuni_peste_plan` -/

/-- `agenti_plan = {g for n in plan.values() for g in lista(n.get("agenti"))}` -/
def agentiPlan (P : List Nod) : List Nat := P.flatMap (fun n => n.agenti.getD [])

/-- py: `agenti_autorizati()` = agenții nodurilor planului plus `stare["agenti_autorizati"]`. -/
def agentiAut (P : PlanAutorizat) : List Nat := agentiPlan P.noduri ++ P.agentiExtra

/-- Id-urile sunt coduri: `i < 1000` = `n<i>`, `1000 ≤ i < 2000` = `N<i-1000>` (același dosar ca `n<i-1000>` la
`casefold`, pe macOS), `i ≥ 2000` = `_n<i>` (id rezervat, începe cu `_`). `cf` = clasa la `casefold` (py: `id.casefold()`). -/
def cf (i : Nat) : Nat := if i < 2000 then i % 1000 else i

/-- py: `str(n["id"]).casefold() in {str(t).casefold() for t in tot}` (coliziunea la `casefold` cu un nod existent). -/
def existaCf (tot : List Nod) (x : Nat) : Bool := tot.any (fun n => cf n.id == cf x)

/-- Ieșirile nodurilor planului autorizat (py: `permise` din `actiuni_peste_plan` la `adauga`). -/
def permisAdauga (P : PlanAutorizat) : List Nat := P.noduri.flatMap (fun n => n.iesiri.getD [])

/-- Ieșirile autorizate: cele ale nodurilor din plan plus cele autorizate înainte (fantomă, doar crește). -/
def iesiriAut (P : PlanAutorizat) : List Nat := permisAdauga P ++ P.iesiriExtra

/-- Ieșire în dosarul propriu al nodului, `_graf/noduri/<id>/` (py: `posixpath.normpath(o)` începe cu acest prefix). În
vectori, codurile 100..199 sunt `_graf/noduri/<id>/f<i>`; codurile ≥ 200 sunt alte căi din `_graf/` (starea, graful,
jurnalul: risc, ca orice cale în afara planului). -/
def subGraf (o : Nat) : Bool := decide (100 ≤ o ∧ o < 200)

/-- **Nod nou fără risc** (py: `nod_nou_fara_risc`): id valid, nerezervat (nu începe cu `_`) și care nu coincide la
`casefold` cu al unui nod din plan (în Python și cu graful curent: `aplica` refuză oricum coliziunea cu graful, vezi
`adaugaNoduri`); `tip` doar mecanic (0) sau continut (2): `cod` ar porni verificarea formală; doar cheile permise (fără `verificare`,
`protejat`, `cvorum`, `formal`, `mutanti`, `escaladare`, `doar`, `fara_verificare`); toate ieșirile în dosarul propriu
sau în `permis` (la `imparte`: ieșirile nodului împărțit; la `adauga`: nimic); toți agenții autorizați; nu `planner`
; cel puțin o ieșire (fără ele, scrierile nodului n-au dosar verificat); `critic` explicit între 1 și 3 și
`max_iter` între 1 și 8 (plafon de cotă). Căile cu `\\`, `~`, `:` sau absolute sunt codurile ≥ 200 (risc). -/
def nodFaraRisc (P : PlanAutorizat) (permis : List Nat) (n : Nod) : Bool :=
  decide (n.id ≠ 0 ∧ n.id < 2000) && !(P.noduri.any (fun p => cf p.id == cf n.id))
  && !(n.iesiri.getD []).isEmpty
  && (n.iesiri.getD []).all (fun o => subGraf o || permis.contains o)
  && (n.agenti.getD []).all (fun g => (agentiAut P).contains g)
  && (n.tip == none || n.tip == some 0 || n.tip == some 2)
  && (match n.critic with | some k => decide (0 < k ∧ k ≤ 3) | none => true)
  && (match n.max_iter with | some k => decide (1 ≤ k ∧ k ≤ 8) | none => true)
  && decide (n.fv = 0)
  && n.verificare.isNone && n.protejat.isNone && n.cvorum.isNone && n.formal.isNone && n.mutanti.isNone
  && n.escaladare.isNone && !n.doar

/-- `critici_efectivi`: py `impl = 1 if tip in ("cod","continut","planner","judecata") or not n.get("verificare") else 0`;
`int(n.get("critic", impl))`. -/
def criticiEfectivi (n : Nod) : Int :=
  let tip := n.tip.getD 0
  let impl : Int := if tip = 1 ∨ tip = 2 ∨ tip = 4 ∨ tip = 5 ∨ n.verificare.getD 0 = 0 then 1 else 0
  if tip = 4 then max (n.critic.getD impl) 2 else n.critic.getD impl

/-- minimul tipului: la planner (4) cel puțin doi critici, ca în `critici_efectivi` din py. -/
def minTip (tip : Nat) (k : Int) : Int := if tip = 4 then max k 2 else k

inductive Camp where
  | iesiri | protejat | verificare | tip | cvorum
  deriving DecidableEq, Repr

inductive Motiv where
  /-- py: `nod nou `id`` -/
  | nodNou (id : Nat)
  /-- py: `` `x`: c schimbat `` -/
  | camp (x : Nat) (c : Camp)
  /-- py: `` `x`: agenti (agenți noi: ...) `` -/
  | agentiNoi (x : Nat) (noi : List Nat)
  /-- py: `` `x`: critic scăzut `` -/
  | criticScazut (x : Nat)
  | formalDezactivat (x : Nat)
  /-- py: `` `x`: formal activat `` -/
  | formalActivat (x : Nat)
  | mutantiSlabiti (x : Nat)
  /-- py: `` `x`: fara_verificare `` -/
  | faraVerificare (x : Nat)
  /-- py: `` `x`: doar scos (lanț mai larg) `` -/
  | doarScos (x : Nat)
  /-- py: `` `x`: escaladare repornită `` -/
  | escaladareRepornita (x : Nat)
  /-- py: `` `x`: nod din plan șters `` -/
  | stergeNod (x : Nat)
  /-- py: `` sablon `rol`: regulă scrisă direct în graf/templates `` -/
  | sablonDirect (rol : Nat)
  /-- py: `` `x`: depinde_de scoase `` -/
  | depScoase (x : Nat)
  /-- py: `` rutare `tip`: agenți scoși din lanț ... `` -/
  | rutareScoase (tip : Nat) (scoase : List Nat)
  /-- py: `` rutare `tip`: agenți noi ... `` -/
  | rutare (tip : Nat) (noi : List Nat)
  deriving DecidableEq, Repr

/-- Inserție într-o listă sortată (recursie structurală, ca `decide` să o poată calcula). -/
def ins (a : Nat) : List Nat → List Nat
  | [] => [a]
  | b :: r => if a ≤ b then a :: b :: r else b :: ins a r

def isort : List Nat → List Nat
  | [] => []
  | a :: r => ins a (isort r)

/-- Fără dubluri, păstrând prima apariție. -/
def dedup : List Nat → List Nat
  | [] => []
  | a :: r => a :: (dedup r).filter (fun b => b != a)

/-- Agenții din `l` care nu sunt în `ex`, sortați și fără dubluri (py: `sorted(set(...) - ...)`). -/
def noiSortati (l ex : List Nat) : List Nat :=
  isort (dedup (l.filter (fun g => g ∉ ex)))

theorem mem_ins {a g : Nat} : ∀ {l : List Nat}, g ∈ ins a l ↔ g = a ∨ g ∈ l
  | [] => by simp [ins]
  | b :: r => by
    unfold ins
    split
    · simp
    · have := @mem_ins a g r
      simp only [List.mem_cons]
      constructor
      · rintro (h | h)
        · exact Or.inr (Or.inl h)
        · rcases this.mp h with h | h
          · exact Or.inl h
          · exact Or.inr (Or.inr h)
      · rintro (h | h | h)
        · exact Or.inr (this.mpr (Or.inl h))
        · exact Or.inl h
        · exact Or.inr (this.mpr (Or.inr h))

theorem mem_isort {g : Nat} : ∀ {l : List Nat}, g ∈ isort l ↔ g ∈ l
  | [] => by simp [isort]
  | a :: r => by
    unfold isort
    rw [mem_ins, @mem_isort g r]
    simp

theorem mem_dedup {g : Nat} : ∀ {l : List Nat}, g ∈ dedup l ↔ g ∈ l
  | [] => by simp [dedup]
  | a :: r => by
    unfold dedup
    rw [List.mem_cons, List.mem_filter, @mem_dedup g r, List.mem_cons]
    by_cases h : g = a <;> simp [h]

def mutantiSlabiti (p : Nod) (nou : Option Mutanti) : Bool :=
  if p.verificare.getD 0 = 0 then false else
  match p.mutanti, nou with
  | some (.configurat prag maxim fisiere), some (.configurat pn mn fn) =>
      decide (pn < prag ∨ mn < maxim ∨ (fisiere.isEmpty ≠ fn.isEmpty) ∨
              ∃ f ∈ fisiere, f ∉ fn)
  | some (.configurat ..), _ => true
  | _, _ => false

/-- Motivele câmpurilor unui `reia`/`modifica`/`imparte` pe nodul `x`, față de nodul `p` din plan
(py: `p = plan.get(x, {})`, apoi corpul `if act in ("reia","modifica","imparte") and x not in nearobate`). -/
def motivCampuri (ap : List Nat) (x : Nat) (p : Nod) (c : Campuri) : List Motiv :=
  -- py: for c in ("iesiri","protejat","verificare","tip","cvorum"): if c in a and a[c] != p.get(c)
  (match c.iesiri with | some v => if v ≠ p.iesiri then [Motiv.camp x .iesiri] else [] | none => [])
  ++ (match c.protejat with | some v => if v ≠ p.protejat then [Motiv.camp x .protejat] else [] | none => [])
  ++ (match c.verificare with | some v => if v ≠ p.verificare then [Motiv.camp x .verificare] else [] | none => [])
  ++ (match c.tip with | some v => if v ≠ p.tip then [Motiv.camp x .tip] else [] | none => [])
  ++ (match c.cvorum with | some v => if v ≠ p.cvorum then [Motiv.camp x .cvorum] else [] | none => [])
  -- py: if "agenti" in a and a["agenti"] != p.get("agenti") and set(lista(a["agenti"])) - agenti_plan
  ++ (match c.agenti with
      | some v => if v ≠ p.agenti ∧ noiSortati (v.getD []) ap ≠ [] then
                    [Motiv.agentiNoi x (noiSortati (v.getD []) ap)] else []
      | none => [])
  -- py: if "critic" in a: nou = int(a["critic"]) (altfel -1); if nou < self.critici_efectivi(p)
  ++ (match c.critic with
      | some v => if (match v with | none => (-1) | some k => minTip (p.tip.getD 0) k) < criticiEfectivi p
                  then [Motiv.criticScazut x] else []
      | none => [])
  ++ (match c.formal with
      | some v => if p.formal = some true ∧ v ≠ some true then [Motiv.formalDezactivat x]
                  else if p.formal ≠ some true ∧ v = some true then [Motiv.formalActivat x] else []
      | none => [])
  ++ (match c.mutanti with
      | some v => if mutantiSlabiti p v then [Motiv.mutantiSlabiti x] else []
      | none => [])
  -- py: if a.get("fara_verificare") and a["fara_verificare"] != p.get("fara_verificare")
  ++ (match c.fv with
      | some v => if v ≠ 0 ∧ v ≠ p.fv then [Motiv.faraVerificare x] else []
      | none => [])
  -- py: if "doar" in a and not a["doar"] and p.get("doar")
  ++ (match c.doar with
      | some v => if v = false ∧ p.doar = true then [Motiv.doarScos x] else []
      | none => [])
  -- py: if "escaladare" in a and a["escaladare"] is not False and p.get("escaladare", True) is False
  ++ (match c.escaladare with
      | some v => if v ≠ some false ∧ p.escaladare = some false then [Motiv.escaladareRepornita x] else []
      | none => [])
  -- py: if "depinde_de" in a and set(lista(p.get("depinde_de"))) - set(lista(a["depinde_de"]))
  ++ (match c.depinde_de with
      | some v => if ∃ d ∈ p.depinde_de, d ∉ v then [Motiv.depScoase x] else []
      | none => [])

/-- Nodul din plan (py: `plan.get(x, {})`; nodul gol are doar `id`). -/
def nodulDin (P : List Nod) (x : Nat) : Nod := (P.find? (fun n => n.id == x)).getD { id := x }

/-- Motivele unei singure acțiuni (corpul buclei `for a in actiuni`). `lant` = `self.lant({}, tip)` curent. -/
def motiveActiune (P : PlanAutorizat) (lant : Nat → List Nat) : Actiune → List Motiv
  -- py: if act in ("adauga","imparte"): motive += [nod nou ...]
  --     doar nodurile cu risc cer; `imparte`: ieșirile nodului împărțit, `adauga`: ale oricărui nod din plan
  | .adauga ns => (ns.filter (fun n => !nodFaraRisc P [] n)).map (fun n => Motiv.nodNou n.id)
  | .imparte x ns c =>
      (ns.filter (fun n => !nodFaraRisc P ((nodulDin P.noduri x).iesiri.getD []) n)).map (fun n => Motiv.nodNou n.id)
        ++ motivCampuri (agentiAut P) x (nodulDin P.noduri x) c
  | .reia x c => motivCampuri (agentiAut P) x (nodulDin P.noduri x) c
  | .modifica x c => motivCampuri (agentiAut P) x (nodulDin P.noduri x) c
  -- py: if act == "rutare": nou = set(ordine) or set(cfg["rutare"].get(tip)); curent = set(self.lant({}, tip));
  --     noi = nou - agenti_plan - curent -> "agenți noi"; scoase = curent - nou -> "agenți scoși din lanț"
  | .rutare t o =>
      let nou := if o.isEmpty then P.cfgLanes t else o
      (if noiSortati (noiSortati nou (agentiAut P)) (lant t) ≠ [] then
        [Motiv.rutare t (noiSortati (noiSortati nou (agentiAut P)) (lant t))] else [])
      ++ (if noiSortati (lant t) nou ≠ [] then [Motiv.rutareScoase t (noiSortati (lant t) nou)] else [])
  -- py: if act == "sterge" and x in plan: motive.append("nod din plan șters")
  | .sterge x => if P.noduri.any (fun n => n.id == x) then [Motiv.stergeNod x] else []
  -- py: if act == "sablon" and regula and len(reguli_meta) < max_reguli_meta: motive.append("regulă scrisă direct")
  | .sablon rol reg => if reg ≠ 0 ∧ P.direct = true then [Motiv.sablonDirect rol] else []
  | .continua => []
  | .necunoscuta => []

/-- `actiuni_peste_plan` fără gardă: motivele tuturor acțiunilor, în ordine. -/
def motive (P : PlanAutorizat) (lant : Nat → List Nat) (A : List Actiune) : List Motiv :=
  A.flatMap (motiveActiune P lant)

/-- `actiuni_peste_plan` întreagă. py: `plan = stare.get("plan_autorizat"); if not self.aprobare_meta or plan is None: return []`. -/
def motiveCuGarda (aprobareMeta : Bool) (P : Option PlanAutorizat) (lant : Nat → List Nat) (A : List Actiune) :
    List Motiv :=
  match aprobareMeta, P with
  | true, some P => motive P lant A
  | _, _ => []

/-! ## Aplicarea: `aplica_meta` -/

/-- Cheia din acțiune (`some v`) înlocuiește valoarea veche `d`. -/
def pun {α : Type} (a : Option (Option α)) (d : Option α) : Option α := match a with | none => d | some v => v

/-- py: `tot[x].update(campuri)` -/
def aplicaCampuri (c : Campuri) (n : Nod) : Nod :=
  { n with
    tip := pun c.tip n.tip, agenti := pun c.agenti n.agenti, doar := c.doar.getD n.doar,
    iesiri := pun c.iesiri n.iesiri, protejat := pun c.protejat n.protejat,
    verificare := pun c.verificare n.verificare, critic := pun c.critic n.critic,
    formal := pun c.formal n.formal, mutanti := pun c.mutanti n.mutanti,
    escaladare := pun c.escaladare n.escaladare, cvorum := pun c.cvorum n.cvorum, fv := c.fv.getD n.fv,
    brief := c.brief.getD n.brief, max_iter := pun c.max_iter n.max_iter, intrari := c.intrari.getD n.intrari,
    resurse := c.resurse.getD n.resurse, depinde_de := c.depinde_de.getD n.depinde_de }

def modif (tot : List Nod) (x : Nat) (f : Nod → Nod) : List Nod :=
  tot.map (fun n => if n.id == x then f n else n)

def existaNod (tot : List Nod) (x : Nat) : Bool := tot.any (fun n => n.id == x)


/-- Acumulatorul buclei: `tot` și `rutare` (cele mai noi întâi; py: dict, ultima atribuire câștigă). -/
abbrev Acc := List Nod × List (Nat × List Nat)

/-- Configurația cu care rulează `aplica_meta`: lanțurile din `agenti.yaml` și detectorul de date personale
(`rf b` = brief-ul cu codul `b` conține date personale; `fun _ => false` când `permite_date_personale` e adevărat). -/
structure Cfg where
  lanes : Nat → List Nat
  rf : Nat → Bool

/-- Adăugarea nodurilor noi. py: `if n.get("id") in tot or not n.get("id"): raise`; brief cu date personale ->
`ValueError` (`verifica_campuri_meta`); `n.setdefault("depinde_de", [])`; `tot[n["id"]] = n`. -/
def adaugaNoduri (rf : Nat → Bool) : List Nod → List Nod → Option (List Nod)
  | tot, [] => some tot
  | tot, n :: r => if n.id = 0 ∨ existaCf tot n.id ∨ rf n.brief = true then none else adaugaNoduri rf (tot ++ [n]) r

/-- py `verifica_campuri_meta`: `null` unde se așteaptă listă (`agenti`, `iesiri`, `protejat`) sau `tip: null`
(`tip necunoscut`) și brief cu date personale refuză acțiunea. -/
def campuriOk (rf : Nat → Bool) (c : Campuri) : Bool :=
  c.tip != some none && c.agenti != some none && c.iesiri != some none && c.protejat != some none
  && (match c.brief with | some b => !rf b | none => true)

/-- Un pas al buclei `for a in actiuni`; `none` = `ValueError` (nimic nu se aplică). -/
def pas (rf : Nat → Bool) : Acc → Actiune → Option Acc
  -- py: if act in ("reia","modifica"): if x not in tot: raise; ...; tot[x].update(campuri)
  | (tot, r), .reia x c =>
      if campuriOk rf c && existaNod tot x then some (modif tot x (aplicaCampuri c), r) else none
  | (tot, r), .modifica x c =>
      if campuriOk rf c && existaNod tot x then some (modif tot x (aplicaCampuri c), r) else none
  -- py: elif act in ("adauga","imparte"): ...
  | (tot, r), .adauga ns => (adaugaNoduri rf tot ns).map (fun t => (t, r))
  | (tot, r), .imparte x ns c =>
      match adaugaNoduri rf tot ns with
      | none => none
      | some t =>
        if campuriOk rf c && existaNod t x then
          -- py: tot[x]["depinde_de"] = list(dict.fromkeys(vechi + [n["id"] for n in lista])); tot[x].update(campuri)
          some (modif t x (fun n => aplicaCampuri c { n with depinde_de := dedup (n.depinde_de ++ ns.map (·.id)) }), r)
        else none
  -- py: elif act == "sterge": dependenți -> raise; tot.pop(x, None)
  | (tot, r), .sterge x =>
      if tot.any (fun n => n.id != x && n.depinde_de.contains x) then none else some (tot.filter (fun n => n.id != x), r)
  -- py: elif act == "sablon": rol invalid sau regulă cu date personale -> raise; altfel doar scrie regula
  | (tot, r), .sablon rol reg => if rol < 4 && !rf reg then some (tot, r) else none
  -- py: elif act == "rutare": tip invalid -> raise; rutare[a["tip"]] = a["ordine"]
  | (tot, r), .rutare t o => if t < 8 then some (tot, (t, o) :: r) else none
  | s, .continua => some s
  | _, .necunoscuta => none

def aplicaAcc (rf : Nat → Bool) : Acc → List Actiune → Option Acc
  | s, [] => some s
  | s, a :: r => (pas rf s a).bind (fun s' => aplicaAcc rf s' r)

/-- Nodurile accesibile prin `depinde_de` din `fr`, în cel mult `k` pași. -/
def ajunge (tot : List Nod) : Nat → List Nat → List Nat
  | 0, fr => fr
  | k + 1, fr => ajunge tot k (fr ++ fr.flatMap (fun d => ((tot.find? (fun n => n.id == d)).map (·.depinde_de)).getD []))

/-- Consumatorii tranzitivi ai nodurilor reluate, prin același graf validat de `aplica_meta`. -/
def consumatori (tot : List Nod) (surse : List Nat) : List Nat :=
  (tot.filter (fun n => !(surse.contains n.id)
    && (ajunge tot tot.length [n.id]).any surse.contains)).map (·.id)

/-- Proiecția stărilor folosite la reluare: aprobat, activ ori în așteptare.
  Nodul coordonator poate fi invalidat din propriul fir. `none` amână întreaga intervenție. -/
def invalidareReluare (tot : List Nod) (surse aprobate active : List Nat) (coordonator : Nat) :
    Option (List Nat) :=
  let afectati := consumatori tot surse
  if afectati.any (fun i => i != coordonator && active.contains i) then none
  else some (afectati.filter (fun i => aprobate.contains i || (i == coordonator && active.contains i)))

/-- py `verifica_graf(tot)`: dependențe către noduri existente, `tip` cunoscut, `cvorum` între 1 și numărul
dependențelor, fără cicluri. -/
def verificaGraf (tot : List Nod) : Bool :=
  tot.all (fun n => n.depinde_de.all (existaNod tot) && decide (n.tip.getD 0 < 8)
      && (match n.cvorum with | some k => decide (1 ≤ k ∧ k ≤ n.depinde_de.length) | none => true))
  && !(tot.any (fun n => (ajunge tot tot.length n.depinde_de).contains n.id))

/-- `aplica_meta`: `none` = excepție (graful rămâne neschimbat: totul se calculează pe copii și se atribuie la
sfârșit). `cfg.lanes` = lanțurile din `agenti.yaml`.
py: `glob = self.sa.get("_rutare_meta", {}).get(tip) or self.cfg["rutare"].get(tip)`: un `ordine` gol readuce cfg. -/
def aplica (cfg : Cfg) (S : Stare) (A : List Actiune) : Option Stare :=
  (aplicaAcc cfg.rf (S.noduri, []) A).bind fun (tot, r) =>
    if verificaGraf tot then
      some { noduri := tot
             lant := fun t => match r.find? (fun e => e.1 == t) with
               | some (_, o) => if o.isEmpty then cfg.lanes t else o
               | none => S.lant t }
    else none

/-- Amprentele sunt coduri. După `sterge`, aceeași definiție din YAML rămâne omisă la resume. -/
def pastreazaStergerea (stearsa : Nat) (curenta : Option Nat) : Bool :=
  curenta.isNone || curenta == some stearsa

example : pastreazaStergerea 1 (some 1) = true := by decide
example : pastreazaStergerea 1 (some 2) = false := by decide

/-! ## Autoritatea -/

/-- `c` nu are mai multă autoritate decât `p`, în raport cu mulțimea de agenți autorizați `ap`. -/
def nodIncl (ap : List Nat) (c p : Nod) : Prop :=
  c.id = p.id ∧ c.iesiri = p.iesiri ∧ c.protejat = p.protejat ∧ c.verificare = p.verificare ∧ c.tip = p.tip
  ∧ c.cvorum = p.cvorum
  ∧ (c.fv = 0 ∨ c.fv = p.fv)
  ∧ criticiEfectivi p ≤ criticiEfectivi c
  ∧ (p.doar = true → c.doar = true)
  ∧ (p.escaladare = some false → c.escaladare = some false)
  ∧ (∀ g ∈ c.agenti.getD [], g ∈ ap)
  ∧ (∀ d ∈ p.depinde_de, d ∈ c.depinde_de)

/-- Un nod fără risc, adus de Meta fără aprobare: nu e în plan, ieșirile lui sunt în dosarul propriu sau autorizate,
agenții autorizați, nu `planner`, `critic` explicit doar pozitiv, fără `fara_verificare`, `verificare` și `protejat`
(o acțiune ulterioară nu le poate pune fără aprobare: ele nu sunt în planul gol al nodului). -/
def liber (P : PlanAutorizat) (c : Nod) : Prop :=
  P.noduri.any (fun p => p.id == c.id) = false
  ∧ (∀ o ∈ c.iesiri.getD [], subGraf o = true ∨ o ∈ iesiriAut P)
  ∧ (∀ g ∈ c.agenti.getD [], g ∈ agentiAut P)
  ∧ (c.tip = none ∨ c.tip = some 0 ∨ c.tip = some 2) ∧ (∀ k, c.critic = some k → 0 < k) ∧ c.fv = 0
  ∧ c.verificare = none ∧ c.protejat = none ∧ c.id < 2000

/-- Autoritatea unui nod: cel mult cea a nodului din plan, sau nod nou fără risc. -/
def inclSauLiber (P : PlanAutorizat) (c : Nod) : Prop :=
  (∃ p, P.noduri.find? (fun n => n.id == c.id) = some p ∧ nodIncl (agentiAut P) c p) ∨ liber P c

/-- `autoritate_inclusa C P` (scris `C ⊑ P`): fiecare nod al lui C e în P și are cel mult autoritatea lui, sau e un nod
nou fără risc (`liber`); agenții sunt din planul P sau din lanțurile autorizate; aceleași
`iesiri`/`protejat`/`verificare`/`tip`/`cvorum`; `critic` ≥; `fara_verificare` doar cel autorizat; `doar` și
`escaladare: false` păstrate. -/
def autoritateInclusa (C : Stare) (P : PlanAutorizat) : Prop :=
  (∀ c ∈ C.noduri, inclSauLiber P c)
  ∧ (∀ t g, g ∈ C.lant t → g ∈ agentiAut P ∨ g ∈ P.lanes t)
  ∧ (∀ t g, g ∈ P.lanes t → g ∈ C.lant t)

scoped infix:50 " ⊑ " => autoritateInclusa


/-! ## Lemele de bază -/

theorem mem_noiSortati {l ex : List Nat} {g : Nat} (hg : g ∈ l) (hn : g ∉ ex) : g ∈ noiSortati l ex := by
  unfold noiSortati
  rw [mem_isort, mem_dedup, List.mem_filter]
  exact ⟨hg, by simpa using hn⟩

theorem noiSortati_nil {l ex : List Nat} (h : noiSortati l ex = []) : ∀ g ∈ l, g ∈ ex := by
  intro g hg
  refine Classical.byContradiction fun hn => ?_
  have : g ∈ noiSortati l ex := by
    exact mem_noiSortati hg hn
  rw [h] at this
  simp at this

theorem criticiEfectivi_cong (n m : Nod) (h1 : n.tip = m.tip) (h2 : n.verificare = m.verificare)
    (h3 : n.critic = m.critic) : criticiEfectivi n = criticiEfectivi m := by
  unfold criticiEfectivi; rw [h1, h2, h3]

theorem criticiEfectivi_some (n : Nod) (k : Int) (h : n.critic = some k) :
    criticiEfectivi n = minTip (n.tip.getD 0) k := by
  unfold criticiEfectivi minTip; rw [h]; rfl

theorem criticiEfectivi_none (n : Nod) (h : n.critic = none) : 0 ≤ criticiEfectivi n := by
  unfold criticiEfectivi; rw [h]; simp only [Option.getD]; split <;> split <;> omega

theorem nodIncl_depinde {ap : List Nat} {n p : Nod} (ds : List Nat) (h : nodIncl ap n p)
    (hd : ∀ d ∈ n.depinde_de, d ∈ ds) : nodIncl ap { n with depinde_de := ds } p := by
  obtain ⟨a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12⟩ := h
  exact ⟨a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, fun d hdp => hd d (a12 d hdp)⟩

/-- Pasul central: o acțiune pe câmpuri fără motiv nu dă mai multă autoritate. -/
theorem incl_campuri {ap : List Nat} {x : Nat} {c p : Nod} {cx : Campuri}
    (hi : nodIncl ap c p) (hpa : ∀ g ∈ p.agenti.getD [], g ∈ ap) (hm : motivCampuri ap x p cx = []) : nodIncl ap (aplicaCampuri cx c) p := by
  obtain ⟨hid, hies, hprot, hver, htip, hcv, hfv, hcr, hdoar, hesc, hag, hdep⟩ := hi
  unfold motivCampuri at hm
  simp only [List.append_eq_nil_iff] at hm
  obtain ⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨m1, m2⟩, m3⟩, m4⟩, m5⟩, m6⟩, m7⟩, _⟩, _⟩, m8⟩, m9⟩, m10⟩, m11⟩ := hm
  unfold nodIncl aplicaCampuri
  simp only
  have e_ies : pun cx.iesiri c.iesiri = p.iesiri := by
    cases h : cx.iesiri with
    | none => simpa [pun] using hies
    | some v => simpa [pun, h] using m1
  have e_prot : pun cx.protejat c.protejat = p.protejat := by
    cases h : cx.protejat with
    | none => simpa [pun] using hprot
    | some v => simpa [pun, h] using m2
  have e_ver : pun cx.verificare c.verificare = p.verificare := by
    cases h : cx.verificare with
    | none => simpa [pun] using hver
    | some v => simpa [pun, h] using m3
  have e_tip : pun cx.tip c.tip = p.tip := by
    cases h : cx.tip with
    | none => simpa [pun] using htip
    | some v => simpa [pun, h] using m4
  have e_cv : pun cx.cvorum c.cvorum = p.cvorum := by
    cases h : cx.cvorum with
    | none => simpa [pun] using hcv
    | some v => simpa [pun, h] using m5
  have e_fv : (cx.fv.getD c.fv = 0 ∨ cx.fv.getD c.fv = p.fv) := by
    cases h : cx.fv with
    | none => simpa [pun] using hfv
    | some v => simp [h] at m8 ⊢; omega
  have e_doar : p.doar = true → cx.doar.getD c.doar = true := by
    intro hp
    cases h : cx.doar with
    | none => simpa [pun] using hdoar hp
    | some v => cases v <;> simp_all
  have e_esc : p.escaladare = some false →
      pun cx.escaladare c.escaladare = some false := by
    intro hp
    cases h : cx.escaladare with
    | none => simpa [pun] using hesc hp
    | some v => simpa [pun, h, hp] using m10
  have e_dep : ∀ d ∈ p.depinde_de, d ∈ cx.depinde_de.getD c.depinde_de := by
    cases h : cx.depinde_de with
    | none => simpa using hdep
    | some v =>
      intro d hd
      simp only [h] at m11
      by_cases hn : ∃ d, d ∈ p.depinde_de ∧ d ∉ v
      · simp [hn] at m11
      · simp only [Option.getD]
        exact Classical.byContradiction fun hc => hn ⟨d, hd, hc⟩
  have e_ag : ∀ g ∈ (pun cx.agenti c.agenti).getD [], g ∈ ap := by
    cases h : cx.agenti with
    | none => simpa [pun] using hag
    | some v =>
      intro g hg
      simp only [h] at m6
      simp only [pun] at hg
      by_cases hv : v = p.agenti
      · subst hv
        exact hpa g hg
      · have : noiSortati (v.getD []) ap = [] := by
          by_cases hn : noiSortati (v.getD []) ap = []
          · exact hn
          · simp [hv, hn] at m6
        exact noiSortati_nil this g hg
  refine ⟨hid, e_ies, e_prot, e_ver, e_tip, e_cv, e_fv, ?_, e_doar, e_esc, e_ag, e_dep⟩
  show criticiEfectivi p ≤ criticiEfectivi (aplicaCampuri cx c)
  have ht : (aplicaCampuri cx c).tip = c.tip := by rw [htip]; exact e_tip
  have hv : (aplicaCampuri cx c).verificare = c.verificare := by rw [hver]; exact e_ver
  cases h : cx.critic with
  | none =>
    have hc : (aplicaCampuri cx c).critic = c.critic := by simp [aplicaCampuri, pun, h]
    rw [criticiEfectivi_cong _ c ht hv hc]
    exact hcr
  | some v =>
    simp only [h] at m7
    cases v with
    | none =>
      have hc : (aplicaCampuri cx c).critic = none := by simp [aplicaCampuri, pun, h]
      have := criticiEfectivi_none (aplicaCampuri cx c) hc
      simp at m7
      omega
    | some k =>
      have hc : (aplicaCampuri cx c).critic = some k := by simp [aplicaCampuri, pun, h]
      rw [criticiEfectivi_some _ k hc]
      have htp : (aplicaCampuri cx c).tip.getD 0 = p.tip.getD 0 := by rw [ht, htip]
      rw [htp]
      simp at m7
      omega


theorem nodulDin_none {P : List Nod} {x : Nat} (h : P.any (fun n => n.id == x) = false) :
    nodulDin P x = { id := x } := by
  have : P.find? (fun n => n.id == x) = none :=
    List.find?_eq_none.mpr (fun n hn hb => List.any_eq_false.mp h n hn hb)
  simp [nodulDin, this]

/-- Pasul central pentru un nod nou fără risc: o acțiune pe câmpuri fără motiv (față de nodul gol din plan) îl
păstrează fără risc. -/
theorem liber_campuri {P : PlanAutorizat} {x : Nat} {c : Nod} {cx : Campuri}
    (hl : liber P c) (hm : motivCampuri (agentiAut P) x { id := x } cx = []) :
    liber P (aplicaCampuri cx c) := by
  obtain ⟨h0, h1, h2, h3, h4, h5, h6, h7, h8⟩ := hl
  unfold motivCampuri at hm
  simp only [List.append_eq_nil_iff] at hm
  obtain ⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨m1, m2⟩, m3⟩, m4⟩, m5⟩, m6⟩, m7⟩, _⟩, _⟩, m8⟩, m9⟩, m10⟩, m11⟩ := hm
  refine ⟨by simpa [aplicaCampuri] using h0, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · cases h : cx.iesiri with
    | none => simpa [aplicaCampuri, pun, h] using h1
    | some v =>
      simp only [h] at m1
      cases v with
      | none => simp [aplicaCampuri, pun, h]
      | some l => simp at m1
  · cases h : cx.agenti with
    | none => simpa [aplicaCampuri, pun, h] using h2
    | some v =>
      simp only [h] at m6
      cases v with
      | none => simp [aplicaCampuri, pun, h]
      | some l =>
        intro g hg
        simp only [aplicaCampuri, pun, h] at hg
        have : noiSortati l (agentiAut P) = [] := by
          by_cases hn : noiSortati l (agentiAut P) = []
          · exact hn
          · simp [hn] at m6
        exact noiSortati_nil this g hg
  · cases h : cx.tip with
    | none => simpa [aplicaCampuri, pun, h] using h3
    | some v =>
      simp only [h] at m4
      cases v with
      | none => simp [aplicaCampuri, pun, h]
      | some l => simp at m4
  · intro k hk
    cases h : cx.critic with
    | none => simp only [aplicaCampuri, pun, h] at hk; exact h4 k hk
    | some v =>
      simp only [h] at m7
      cases v with
      | none => simp [criticiEfectivi, minTip] at m7
      | some j =>
        simp only [aplicaCampuri, pun, h] at hk
        cases hk
        simp [criticiEfectivi, minTip] at m7
        omega
  · cases h : cx.fv with
    | none => simpa [aplicaCampuri, h] using h5
    | some v =>
      simp only [h] at m8
      simp only [aplicaCampuri, h, Option.getD]
      by_cases hv : v = 0
      · exact hv
      · simp [hv] at m8
  · cases h : cx.verificare with
    | none => simpa [aplicaCampuri, pun, h] using h6
    | some v =>
      simp only [h] at m3
      cases v with
      | none => simp [aplicaCampuri, pun, h]
      | some l => simp at m3
  · cases h : cx.protejat with
    | none => simpa [aplicaCampuri, pun, h] using h7
    | some v =>
      simp only [h] at m2
      cases v with
      | none => simp [aplicaCampuri, pun, h]
      | some l => simp at m2
  · simpa [aplicaCampuri] using h8

/-! ## Invariantul buclei din `aplica_meta` -/

/-- Lanțul pe care îl dă o rutare în așteptare (`ordine` gol readuce lanțul din config). -/
def efectiv (P : PlanAutorizat) (e : Nat × List Nat) : List Nat := if e.2.isEmpty then P.cfgLanes e.1 else e.2

/-- Invariantul pe acumulator: nodurile au cel mult autoritatea planului; rutările în așteptare numesc doar
agenți din plan sau din lanțul de dinainte de intervenție (`lant0`) și nu scot niciun agent din el. -/
def InvAcc (P : PlanAutorizat) (lant0 : Nat → List Nat) (s : Acc) : Prop :=
  (∀ c ∈ s.1, inclSauLiber P c)
  ∧ (∀ e ∈ s.2, ∀ g ∈ efectiv P e, g ∈ agentiAut P ∨ g ∈ lant0 e.1)
  ∧ (∀ e ∈ s.2, ∀ g ∈ lant0 e.1, g ∈ efectiv P e)

theorem agenti_in_plan {P : PlanAutorizat} {x : Nat} {p : Nod} (h : P.noduri.find? (fun n => n.id == x) = some p) :
    ∀ g ∈ p.agenti.getD [], g ∈ agentiAut P := by
  intro g hg
  unfold agentiAut agentiPlan
  rw [List.mem_append, List.mem_flatMap]
  exact Or.inl ⟨p, List.mem_of_find?_eq_some h, hg⟩

theorem nodulDin_eq {P : List Nod} {c p : Nod} {x : Nat} (hf : P.find? (fun n => n.id == c.id) = some p)
    (hx : c.id = x) : nodulDin P x = p := by
  subst hx; simp [nodulDin, hf]

theorem nodulDin_iesiri (P : PlanAutorizat) (x : Nat) :
    ∀ o ∈ (nodulDin P.noduri x).iesiri.getD [], o ∈ iesiriAut P := by
  intro o ho
  unfold nodulDin at ho
  cases h : P.noduri.find? (fun n => n.id == x) with
  | none => simp [h] at ho
  | some p =>
    simp only [h, Option.getD] at ho
    unfold iesiriAut permisAdauga
    rw [List.mem_append, List.mem_flatMap]
    exact Or.inl ⟨p, List.mem_of_find?_eq_some h, ho⟩

theorem adauga_mem {rf : Nat → Bool} {ns : List Nod} :
    ∀ {tot t : List Nod}, adaugaNoduri rf tot ns = some t → ∀ c, c ∈ t ↔ c ∈ tot ∨ c ∈ ns := by
  induction ns with
  | nil => intro tot t h c; simp [adaugaNoduri] at h; subst h; simp
  | cons n r ih =>
    intro tot t h c
    simp only [adaugaNoduri] at h
    split at h
    · cases h
    · rw [ih h c]
      simp only [List.mem_append, List.mem_cons, List.not_mem_nil, or_false]
      constructor
      · rintro ((h | h) | h)
        · exact Or.inl h
        · exact Or.inr (Or.inl h)
        · exact Or.inr (Or.inr h)
      · rintro (h | h | h)
        · exact Or.inl (Or.inl h)
        · exact Or.inl (Or.inr h)
        · exact Or.inr h

theorem fara_risc_din_motive {P : PlanAutorizat} {perm : List Nat} {ns : List Nod}
    (h : (ns.filter (fun n => !nodFaraRisc P perm n)).map (fun n => Motiv.nodNou n.id) = []) :
    ∀ n ∈ ns, nodFaraRisc P perm n = true := by
  intro n hn
  refine Classical.byContradiction fun hc => ?_
  have hf : n ∈ ns.filter (fun n => !nodFaraRisc P perm n) := List.mem_filter.mpr ⟨hn, by simpa using hc⟩
  have : (ns.filter (fun n => !nodFaraRisc P perm n)).map (fun n => Motiv.nodNou n.id) ≠ [] :=
    List.ne_nil_of_mem (List.mem_map_of_mem hf)
  exact this h

theorem nodFaraRisc_liber {P : PlanAutorizat} {perm : List Nat} {n : Nod}
    (hperm : ∀ o ∈ perm, o ∈ iesiriAut P) (h : nodFaraRisc P perm n = true) : liber P n := by
  unfold nodFaraRisc at h
  simp only [Bool.and_eq_true, Bool.not_eq_true', List.all_eq_true, Bool.or_eq_true, decide_eq_true_eq,
    List.contains_iff_mem, Option.isNone_iff_eq_none] at h
  obtain ⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨hid, hnp⟩, _⟩, h1⟩, h2⟩, h3⟩, h4⟩, _⟩, h5⟩, h6⟩, h7⟩, _⟩, _⟩, _⟩, _⟩, _⟩ := h
  have h0 : P.noduri.any (fun p => p.id == n.id) = false := by
    refine Bool.eq_false_iff.mpr (fun hc => ?_)
    obtain ⟨p, hp, hpe⟩ := List.any_eq_true.mp hc
    have hpe' : p.id = n.id := by simpa using hpe
    exact List.any_eq_false.mp hnp p hp (by simp [hpe'])
  refine ⟨h0, ?_, ?_, ?_, ?_, h5, h6, h7, hid.2⟩
  · intro o ho
    rcases h1 o ho with h | h
    · exact Or.inl h
    · exact Or.inr (hperm o h)
  · exact h2
  · rcases h3 with (h | h) | h
    · exact Or.inl (beq_iff_eq.mp h)
    · exact Or.inr (Or.inl (beq_iff_eq.mp h))
    · exact Or.inr (Or.inr (beq_iff_eq.mp h))
  · intro k hk
    simp [hk] at h4
    exact h4.1

/-- Un `modif` cu un `f` care păstrează relația pe nodul `x` păstrează invariantul nodurilor. -/
theorem inv_modif {P : PlanAutorizat} {tot : List Nod} {x : Nat} {f : Nod → Nod}
    (hI : ∀ c ∈ tot, inclSauLiber P c)
    (hf : ∀ c ∈ tot, c.id = x → inclSauLiber P c → (f c).id = c.id ∧ inclSauLiber P (f c)) :
    ∀ c ∈ modif tot x f, inclSauLiber P c := by
  intro c hc
  unfold modif at hc
  rw [List.mem_map] at hc
  obtain ⟨n, hn, hnc⟩ := hc
  by_cases hid : n.id = x
  · have := hf n hn hid (hI n hn)
    simp only [hid, beq_self_eq_true, ite_true] at hnc
    subst hnc
    exact this.2
  · have : (n.id == x) = false := by simpa using hid
    simp only [this] at hnc
    subst hnc
    exact hI n hn


/-- Pasul `reia`/`modifica`/`imparte` fără motive păstrează invariantul nodurilor. -/
theorem inv_campuri {P : PlanAutorizat} {tot : List Nod} {x : Nat} {cx : Campuri} {g : Nod → Nod}
    (hI : ∀ c ∈ tot, inclSauLiber P c)
    (hg : ∀ n, inclSauLiber P n → inclSauLiber P (g n) ∧ (g n).id = n.id)
    (hm : motivCampuri (agentiAut P) x (nodulDin P.noduri x) cx = []) :
    ∀ c ∈ modif tot x (fun n => aplicaCampuri cx (g n)), inclSauLiber P c := by
  apply inv_modif hI
  intro c _ hx hc
  obtain ⟨h1, h2⟩ := hg c hc
  have hid : (aplicaCampuri cx (g c)).id = c.id := by simp [aplicaCampuri, h2]
  refine ⟨hid, ?_⟩
  rcases h1 with ⟨p, hp, hinc⟩ | hl
  · rw [h2] at hp
    have hd := nodulDin_eq hp hx
    rw [hd] at hm
    left
    refine ⟨p, ?_, incl_campuri hinc (agenti_in_plan hp) hm⟩
    rw [hid]; exact hp
  · right
    have h0 : P.noduri.any (fun n => n.id == x) = false := by
      have := hl.1
      rw [h2, hx] at this
      exact this
    rw [nodulDin_none h0] at hm
    exact liber_campuri hl hm

theorem pas_inv {rf : Nat → Bool} {P : PlanAutorizat} {lant0 : Nat → List Nat} {s s' : Acc} {a : Actiune}
    (hI : InvAcc P lant0 s) (hm : motiveActiune P lant0 a = []) (hp : pas rf s a = some s') :
    InvAcc P lant0 s' := by
  obtain ⟨tot, r⟩ := s
  obtain ⟨hI1, hI2, hI3⟩ := hI
  have idg : ∀ n, inclSauLiber P n → inclSauLiber P (id n) ∧ (id n).id = n.id :=
    fun n h => ⟨h, rfl⟩
  cases a with
  | reia x cx =>
    simp only [pas] at hp
    split at hp
    · cases hp
      exact ⟨inv_campuri (g := id) hI1 idg hm, hI2, hI3⟩
    · cases hp
  | modifica x cx =>
    simp only [pas] at hp
    split at hp
    · cases hp
      exact ⟨inv_campuri (g := id) hI1 idg hm, hI2, hI3⟩
    · cases hp
  | adauga ns =>
    simp only [motiveActiune] at hm
    have hr := fara_risc_din_motive hm
    simp only [pas] at hp
    cases h : adaugaNoduri rf tot ns with
    | none => simp [h] at hp
    | some t =>
      simp only [h, Option.map_some, Option.some.injEq] at hp
      subst hp
      refine ⟨?_, hI2, hI3⟩
      intro c hc
      rcases (adauga_mem h c).mp hc with h' | h'
      · exact hI1 c h'
      · exact Or.inr (nodFaraRisc_liber (fun o ho => by simp at ho) (hr c h'))
  | imparte x ns cx =>
    simp only [motiveActiune, List.append_eq_nil_iff] at hm
    obtain ⟨hn, hm⟩ := hm
    have hr := fara_risc_din_motive hn
    simp only [pas] at hp
    cases h : adaugaNoduri rf tot ns with
    | none => simp [h] at hp
    | some t =>
      simp only [h] at hp
      split at hp
      · cases hp
        have hIt : ∀ c ∈ t, inclSauLiber P c := by
          intro c hc
          rcases (adauga_mem h c).mp hc with h' | h'
          · exact hI1 c h'
          · exact Or.inr (nodFaraRisc_liber (nodulDin_iesiri P x) (hr c h'))
        refine ⟨inv_campuri (g := fun n => { n with depinde_de := dedup (n.depinde_de ++ ns.map (·.id)) })
          hIt ?_ hm, hI2, hI3⟩
        intro n hn'
        refine ⟨?_, rfl⟩
        rcases hn' with ⟨p, hp', hinc⟩ | hl
        · exact Or.inl ⟨p, hp', nodIncl_depinde _ hinc (fun d hd => mem_dedup.mpr (List.mem_append.mpr (Or.inl hd)))⟩
        · exact Or.inr hl
      · cases hp
  | sterge x =>
    simp only [pas] at hp
    split at hp
    · cases hp
    · cases hp
      refine ⟨?_, hI2, hI3⟩
      intro c hc
      exact hI1 c (List.mem_filter.mp hc).1
  | sablon rol reg =>
    simp only [pas] at hp
    split at hp
    · cases hp; exact ⟨hI1, hI2, hI3⟩
    · cases hp
  | rutare t o =>
    simp only [pas] at hp
    split at hp
    · cases hp
      simp only [motiveActiune, List.append_eq_nil_iff] at hm
      obtain ⟨hmn, hms⟩ := hm
      -- lanțul nou: ordine sau, dacă e goală, cel din config
      have hnoi : noiSortati (noiSortati (if o.isEmpty then P.cfgLanes t else o) (agentiAut P)) (lant0 t) = [] := by
        simpa using hmn
      have hsc : noiSortati (lant0 t) (if o.isEmpty then P.cfgLanes t else o) = [] := by
        simpa using hms
      refine ⟨hI1, ?_, ?_⟩
      · intro e he g hg
        simp only [List.mem_cons] at he
        rcases he with he | he
        · subst he
          have hg' : g ∈ (if o.isEmpty then P.cfgLanes t else o) := hg
          by_cases hg1 : g ∈ agentiAut P
          · exact Or.inl hg1
          · exact Or.inr (noiSortati_nil hnoi g (mem_noiSortati hg' hg1))
        · exact hI2 e he g hg
      · intro e he g hg
        simp only [List.mem_cons] at he
        rcases he with he | he
        · subst he
          exact noiSortati_nil hsc g hg
        · exact hI3 e he g hg
    · cases hp
  | continua =>
    simp only [pas] at hp
    cases hp; exact ⟨hI1, hI2, hI3⟩
  | necunoscuta => simp [pas] at hp


theorem aplicaAcc_inv {rf : Nat → Bool} {P : PlanAutorizat} {lant0 : Nat → List Nat} :
    ∀ (A : List Actiune) (s s' : Acc), InvAcc P lant0 s → (∀ a ∈ A, motiveActiune P lant0 a = []) →
      aplicaAcc rf s A = some s' → InvAcc P lant0 s' := by
  intro A
  induction A with
  | nil => intro s s' hI _ h; simp [aplicaAcc] at h; subst h; exact hI
  | cons a r ih =>
    intro s s' hI hm h
    simp only [aplicaAcc] at h
    cases hp : pas rf s a with
    | none => simp [hp] at h
    | some s1 =>
      simp only [hp, Option.bind_some] at h
      exact ih s1 s' (pas_inv hI (hm a (List.mem_cons_self ..)) hp)
        (fun b hb => hm b (List.mem_cons_of_mem _ hb)) h

/-- Forma unui rezultat al `aplica`: vine dintr-o bucla reușită (`aplicaAcc`) și din lanțurile calculate din `r`. -/
theorem aplica_some {cfg : Cfg} {S C' : Stare} {A : List Actiune} (ha : aplica cfg S A = some C') :
    ∃ tot r, aplicaAcc cfg.rf (S.noduri, []) A = some (tot, r) ∧
      C' = { noduri := tot
             lant := fun t => match r.find? (fun e => e.1 == t) with
               | some (_, o) => if o.isEmpty then cfg.lanes t else o
               | none => S.lant t } := by
  unfold aplica at ha
  cases hacc : aplicaAcc cfg.rf (S.noduri, []) A with
  | none => simp [hacc] at ha
  | some s' =>
    obtain ⟨tot, r⟩ := s'
    simp only [hacc, Option.bind_some] at ha
    split at ha
    · exact ⟨tot, r, rfl, (Option.some.inj ha).symm⟩
    · cases ha

/-! ## Teorema centrală: neescaladarea -/

/-- **Neescaladare (un pas).** Dacă planul curent `C` nu are mai multă autoritate decât planul autorizat `P`
(`C ⊑ P`), lanțurile din `cfg` sunt cele din plan (`cfg.lanes = P.cfgLanes`) și garda nu cere nimic
(`motive P C.lant A = []`), atunci orice rezultat al `aplica` nu are mai multă autoritate decât `P`. -/
theorem neescaladare (cfg : Cfg) (P : PlanAutorizat) (C C' : Stare) (A : List Actiune)
    (hcfg : ∀ t, cfg.lanes t = P.cfgLanes t)
    (hC : C ⊑ P) (hm : motive P C.lant A = []) (ha : aplica cfg C A = some C') : C' ⊑ P := by
  obtain ⟨tot, r, hacc, hC'⟩ := aplica_some ha
  subst hC'
  · -- aplicaAcc reușit
    have hI : InvAcc P C.lant (C.noduri, []) := ⟨hC.1, by simp, by simp⟩
    have hm' : ∀ a ∈ A, motiveActiune P C.lant a = [] := fun a ha' =>
      List.flatMap_eq_nil_iff.mp hm a ha'
    obtain ⟨h1, h2, h3⟩ := aplicaAcc_inv A _ _ hI hm' hacc
    refine ⟨h1, ?_, ?_⟩
    · intro t g hg
      simp only at hg
      cases hf : r.find? (fun e => e.1 == t) with
      | none => simp only [hf] at hg; exact hC.2.1 t g hg
      | some e =>
        simp only [hf] at hg
        have he := List.mem_of_find?_eq_some hf
        have hte : e.1 = t := by simpa using List.find?_some hf
        have hef : g ∈ efectiv P e := by
          unfold efectiv; rw [hte, ← hcfg t]; exact hg
        rcases h2 e he g hef with h | h
        · exact Or.inl h
        · rw [hte] at h
          exact hC.2.1 t g h
    · intro t g hg
      simp only
      cases hf : r.find? (fun e => e.1 == t) with
      | none => simp only [hf]; exact hC.2.2 t g hg
      | some e =>
        simp only [hf]
        have he := List.mem_of_find?_eq_some hf
        have hte : e.1 = t := by simpa using List.find?_some hf
        have hh : g ∈ efectiv P e := h3 e he g (by rw [hte]; exact hC.2.2 t g hg)
        unfold efectiv at hh; rw [hte, ← hcfg t] at hh; exact hh


/-! ## Secvențe de intervenții -/

/-- O intervenție a Meta-Agentului în modul cu aprobare: dacă garda nu cere nimic, acțiunile se aplică (iar o eroare
`ValueError` lasă graful neschimbat); altfel rularea așteaptă omul și planul nu se mișcă
(py: `meta` -> `meta_in_asteptare`). -/
def intervine (cfg : Cfg) (P : PlanAutorizat) (C : Stare) (A : List Actiune) : Stare :=
  if motive P C.lant A = [] then (match aplica cfg C A with | some C' => C' | none => C) else C

/-- Intervențiile se succed (planul autorizat `P` rămâne cel de la începutul secvenței). -/
def secventa (cfg : Cfg) (P : PlanAutorizat) : Stare → List (List Actiune) → Stare
  | C, [] => C
  | C, A :: r => secventa cfg P (intervine cfg P C A) r

theorem intervine_pastreaza (cfg : Cfg) (P : PlanAutorizat) (hcfg : ∀ t, cfg.lanes t = P.cfgLanes t)
    (C : Stare) (A : List Actiune) (hC : C ⊑ P) : intervine cfg P C A ⊑ P := by
  unfold intervine
  split
  · rename_i hm
    cases ha : aplica cfg C A with
    | none => simpa using hC
    | some C' => simpa using neescaladare cfg P C C' A hcfg hC hm ha
  · exact hC

/-- **Neescaladare pe o secvență arbitrară de intervenții** (inducție pe listă): invariantul `C ⊑ P` se
păstrează după orice număr de intervenții, oricare ar fi acțiunile. -/
theorem neescaladare_secventa (cfg : Cfg) (P : PlanAutorizat) (hcfg : ∀ t, cfg.lanes t = P.cfgLanes t) :
    ∀ (Bs : List (List Actiune)) (C : Stare), C ⊑ P → secventa cfg P C Bs ⊑ P := by
  intro Bs
  induction Bs with
  | nil => intro C h; exact h
  | cons A r ih => intro C h; exact ih _ (intervine_pastreaza cfg P hcfg C A h)

/-- **Lanțurile autorizate nu se micșorează fără aprobare** (un pas): fiecare agent din lanțul autorizat al unui rol
rămâne în lanțul curent. Corolar al neescaladării (`C ⊑ P` include `P.lanes t ⊆ C.lant t`). -/
theorem lanturile_nu_se_micsoreaza (cfg : Cfg) (P : PlanAutorizat) (C C' : Stare) (A : List Actiune)
    (hcfg : ∀ t, cfg.lanes t = P.cfgLanes t) (hC : C ⊑ P) (hm : motive P C.lant A = [])
    (ha : aplica cfg C A = some C') : ∀ t g, g ∈ P.lanes t → g ∈ C'.lant t :=
  (neescaladare cfg P C C' A hcfg hC hm ha).2.2

/-- Pe o secvență arbitrară de intervenții fără aprobare: fiecare lanț curent îl conține pe cel autorizat. -/
theorem lanturile_nu_se_micsoreaza_secventa (cfg : Cfg) (P : PlanAutorizat)
    (hcfg : ∀ t, cfg.lanes t = P.cfgLanes t) (Bs : List (List Actiune)) (C : Stare) (hC : C ⊑ P) :
    ∀ t g, g ∈ P.lanes t → g ∈ (secventa cfg P C Bs).lant t :=
  (neescaladare_secventa cfg P hcfg Bs C hC).2.2

/-! ## Acoperirea: nodurile planului autorizat nu dispar fără om -/

/-- Fiecare nod din planul autorizat `P` are în `C` un nod cu același id. -/
def acopera (C : Stare) (P : PlanAutorizat) : Prop := ∀ p ∈ P.noduri, ∃ c ∈ C.noduri, c.id = p.id

theorem pas_acopera {rf : Nat → Bool} {P : PlanAutorizat} {lant0 : Nat → List Nat} {s s' : Acc} {a : Actiune}
    (hI : ∀ p ∈ P.noduri, ∃ c ∈ s.1, c.id = p.id) (hm : motiveActiune P lant0 a = [])
    (hp : pas rf s a = some s') : ∀ p ∈ P.noduri, ∃ c ∈ s'.1, c.id = p.id := by
  obtain ⟨tot, r⟩ := s
  have hmodif : ∀ (l : List Nod) (x : Nat) (f : Nod → Nod), (∀ n, (f n).id = n.id) →
      (∀ p ∈ P.noduri, ∃ c ∈ l, c.id = p.id) → ∀ p ∈ P.noduri, ∃ c ∈ modif l x f, c.id = p.id := by
    intro l x f hf hl p hpP
    obtain ⟨c, hc, hcid⟩ := hl p hpP
    refine ⟨if c.id == x then f c else c, ?_, ?_⟩
    · unfold modif; rw [List.mem_map]; exact ⟨c, hc, rfl⟩
    · by_cases h : (c.id == x) = true
      · show (if c.id == x then f c else c).id = p.id
        have e : (if c.id == x then f c else c) = f c := by simp [h]
        rw [e, hf]; exact hcid
      · show (if c.id == x then f c else c).id = p.id
        have e : (if c.id == x then f c else c) = c := by simp [h]
        rw [e]; exact hcid
  cases a with
  | reia x cx =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hmodif tot x _ (fun n => rfl) hI
    · cases hp
  | modifica x cx =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hmodif tot x _ (fun n => rfl) hI
    · cases hp
  | adauga ns =>
    simp only [pas] at hp
    cases h : adaugaNoduri rf tot ns with
    | none => simp [h] at hp
    | some t =>
      simp only [h, Option.map_some, Option.some.injEq] at hp
      subst hp
      intro p hpP
      obtain ⟨c, hc, hcid⟩ := hI p hpP
      exact ⟨c, ((adauga_mem h c).mpr (Or.inl hc)), hcid⟩
  | imparte x ns cx =>
    simp only [pas] at hp
    cases h : adaugaNoduri rf tot ns with
    | none => simp [h] at hp
    | some t =>
      simp only [h] at hp
      split at hp
      · cases hp
        exact hmodif t x _ (fun n => rfl) (fun p hpP => by
          obtain ⟨c, hc, hcid⟩ := hI p hpP
          exact ⟨c, ((adauga_mem h c).mpr (Or.inl hc)), hcid⟩)
      · cases hp
  | sterge x =>
    simp only [pas] at hp; split at hp
    · cases hp
    · cases hp
      intro p hpP
      obtain ⟨c, hc, hcid⟩ := hI p hpP
      refine ⟨c, List.mem_filter.mpr ⟨hc, ?_⟩, hcid⟩
      -- motivul nul: `x` nu e în plan, deci `c.id = p.id ≠ x`
      have hx : P.noduri.any (fun n => n.id == x) = false := by
        by_cases h : P.noduri.any (fun n => n.id == x) = true
        · simp [motiveActiune, h] at hm
        · simpa using h
      have : p.id ≠ x := by
        intro h; rw [List.any_eq_false] at hx; exact hx p hpP (by simpa using h)
      simpa [hcid] using this
  | sablon rol reg =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hI
    · cases hp
  | rutare t o =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hI
    · cases hp
  | continua => simp only [pas] at hp; cases hp; exact hI
  | necunoscuta => simp [pas] at hp

theorem aplicaAcc_acopera {rf : Nat → Bool} {P : PlanAutorizat} {lant0 : Nat → List Nat} :
    ∀ (A : List Actiune) (s s' : Acc), (∀ p ∈ P.noduri, ∃ c ∈ s.1, c.id = p.id) →
      (∀ a ∈ A, motiveActiune P lant0 a = []) → aplicaAcc rf s A = some s' →
      ∀ p ∈ P.noduri, ∃ c ∈ s'.1, c.id = p.id := by
  intro A
  induction A with
  | nil => intro s s' hI _ h; simp [aplicaAcc] at h; subst h; exact hI
  | cons a r ih =>
    intro s s' hI hm h
    simp only [aplicaAcc] at h
    cases hp : pas rf s a with
    | none => simp [hp] at h
    | some s1 =>
      simp only [hp, Option.bind_some] at h
      exact ih s1 s' (pas_acopera hI (hm a (List.mem_cons_self ..)) hp)
        (fun b hb => hm b (List.mem_cons_of_mem _ hb)) h

/-- **Acoperire (un pas).** Dacă garda nu cere nimic (`motive = []`), fiecare nod din planul autorizat `P` rămâne
în graful rezultat: Meta nu poate scoate fără om un nod aprobat (de ex. cel cu testul de acceptare). -/
theorem acoperire (cfg : Cfg) (P : PlanAutorizat) (C C' : Stare) (A : List Actiune)
    (hC : acopera C P) (hm : motive P C.lant A = []) (ha : aplica cfg C A = some C') : acopera C' P := by
  obtain ⟨tot, r, hacc, hC'⟩ := aplica_some ha
  subst hC'
  have hm' : ∀ a ∈ A, motiveActiune P C.lant a = [] := fun a ha' => List.flatMap_eq_nil_iff.mp hm a ha'
  exact aplicaAcc_acopera (rf := cfg.rf) (lant0 := C.lant) A (C.noduri, []) (tot, r) (fun p hp => hC p hp) hm' hacc

theorem intervine_acopera (cfg : Cfg) (P : PlanAutorizat) (C : Stare) (A : List Actiune) (hC : acopera C P) :
    acopera (intervine cfg P C A) P := by
  unfold intervine
  split
  · rename_i hm
    cases ha : aplica cfg C A with
    | none => simpa using hC
    | some C' => simpa using acoperire cfg P C C' A hC hm ha
  · exact hC

/-- **Acoperire pe o secvență arbitrară de intervenții** (inducție pe listă): fiecare nod din planul autorizat
rămâne în graf cât timp nicio intervenție nu e aprobată de om. -/
theorem acoperire_secventa (cfg : Cfg) (P : PlanAutorizat) :
    ∀ (Bs : List (List Actiune)) (C : Stare), acopera C P → acopera (secventa cfg P C Bs) P := by
  intro Bs
  induction Bs with
  | nil => intro C h; exact h
  | cons A r ih => intro C h; exact ih _ (intervine_acopera cfg P C A h)

/-! ## Aprobarea umană și refuzul -/

/-- py: `{a.get("nod")} | {n.get("id") for a ... for n in a.get("noduri")}` (nodurile atinse de acțiuni). -/
def atinseAct : Actiune → List Nat
  | .reia x _ => [x]
  | .modifica x _ => [x]
  | .adauga ns => ns.map (·.id)
  | .imparte x ns _ => x :: ns.map (·.id)
  | .sterge x => [x]
  | _ => []

def atinse (A : List Actiune) : List Nat := A.flatMap atinseAct

/-- py (`rezolva_meta_asteptata`): `plan_autorizat.update({i: v for i, v in plan_nod_cu_campuri().items() if i in atinse})`, apoi nodurile șterse
cu aprobarea omului ies din plan (`plan_autorizat.pop`).
`lanes` (fantoma) devine lanțurile curente: baza nouă, autorizată de om. -/
def actualizeazaPlan (P : PlanAutorizat) (A : List Actiune) (C' : Stare) : PlanAutorizat :=
  let noi := C'.noduri.filter (fun n => (atinse A).contains n.id)
  { noduri := noi ++ P.noduri.filter (fun p => !(atinse A).contains p.id)
    direct := P.direct
    agentiExtra := agentiAut P ++ agentiPlan noi
    iesiriExtra := iesiriAut P ++ noi.flatMap (fun n => n.iesiri.getD [])
    cfgLanes := P.cfgLanes
    lanes := fun t => C'.lant t }

inductive Decizie where
  | aprobat | respins
  deriving DecidableEq, Repr

/-- `rezolva_meta_asteptata`: aprobat -> `aplica_meta` apoi `plan_autorizat.update(...)`; eroare la aplicare sau
respins -> nimic nu se schimbă (respingerea doar trimite feedback Meta-Agentului). -/
def rezolva (cfg : Cfg) (P : PlanAutorizat) (C : Stare) (A : List Actiune) :
    Decizie → PlanAutorizat × Stare
  | .respins => (P, C)
  | .aprobat => match aplica cfg C A with
      | some C' => (actualizeazaPlan P A C', C')
      | none => (P, C)

/-- **Un refuz lasă planul (autorizat și curent) neschimbat.** -/
theorem refuz_neschimbat (cfg : Cfg) (P : PlanAutorizat) (C : Stare) (A : List Actiune) :
    rezolva cfg P C A .respins = (P, C) := rfl

/-- O aprobare care nu se mai poate aplica (`ValueError`) lasă totul neschimbat. -/
theorem aprobare_esuata_neschimbata (cfg : Cfg) (P : PlanAutorizat) (C : Stare) (A : List Actiune)
    (h : aplica cfg C A = none) : rezolva cfg P C A .aprobat = (P, C) := by
  simp [rezolva, h]

/-- Fiecare nod din rezultat e din `C` sau a fost atins de acțiuni (urmărit pe bucla `pas`). -/
theorem pas_atins {rf : Nat → Bool} {C0 : List Nod} {T : List Nat} {s s' : Acc} {a : Actiune}
    (hJ : ∀ c ∈ s.1, c ∈ C0 ∨ c.id ∈ T) (hT : ∀ y ∈ atinseAct a, y ∈ T) (hp : pas rf s a = some s') :
    ∀ c ∈ s'.1, c ∈ C0 ∨ c.id ∈ T := by
  obtain ⟨tot, r⟩ := s
  have hmodif : ∀ (l : List Nod), (∀ c ∈ l, c ∈ C0 ∨ c.id ∈ T) → ∀ (x : Nat) (f : Nod → Nod),
      (∀ n, (f n).id = n.id) → x ∈ T → ∀ c ∈ modif l x f, c ∈ C0 ∨ c.id ∈ T := by
    intro l hJ x f hf hx c hc
    unfold modif at hc
    rw [List.mem_map] at hc
    obtain ⟨n, hn, hnc⟩ := hc
    by_cases hid : (n.id == x) = true
    · simp only [hid, ite_true] at hnc
      subst hnc
      right
      rw [hf]
      simpa using (show n.id = x by simpa using hid) ▸ hx
    · simp only [hid] at hnc
      subst hnc
      exact hJ n hn
  have hadd : ∀ (ns : List Nod) (t : List Nod), (∀ n ∈ ns, n.id ∈ T) → (∀ c ∈ t, c ∈ C0 ∨ c.id ∈ T) →
      ∀ t', adaugaNoduri rf t ns = some t' → ∀ c ∈ t', c ∈ C0 ∨ c.id ∈ T := by
    intro ns
    induction ns with
    | nil => intro t _ ht t' h; simp [adaugaNoduri] at h; subst h; exact ht
    | cons n r ih =>
      intro t hns ht t' h c hc
      simp only [adaugaNoduri] at h
      split at h
      · cases h
      · refine ih (t ++ [n]) (fun m hm => hns m (List.mem_cons_of_mem _ hm)) ?_ t' h c hc
        intro d hd
        rcases List.mem_append.mp hd with hd | hd
        · exact ht d hd
        · right; simp at hd; subst hd; exact hns _ (List.mem_cons_self ..)
  cases a with
  | reia x cx =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hmodif tot hJ x _ (fun n => rfl) (hT x (by simp [atinseAct]))
    · cases hp
  | modifica x cx =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hmodif tot hJ x _ (fun n => rfl) (hT x (by simp [atinseAct]))
    · cases hp
  | adauga ns =>
    simp only [pas] at hp
    cases h : adaugaNoduri rf tot ns with
    | none => simp [h] at hp
    | some t =>
      simp only [h, Option.map_some, Option.some.injEq] at hp
      subst hp
      exact hadd ns tot (fun n hn => hT n.id (by simp [atinseAct]; exact ⟨n, hn, rfl⟩)) hJ t h
  | imparte x ns cx =>
    simp only [pas] at hp
    cases h : adaugaNoduri rf tot ns with
    | none => simp [h] at hp
    | some t =>
      simp only [h] at hp
      split at hp
      · cases hp
        have ht := hadd ns tot (fun n hn => hT n.id (by simp [atinseAct]; exact Or.inr ⟨n, hn, rfl⟩)) hJ t h
        exact hmodif t ht x _ (fun n => rfl) (hT x (by simp [atinseAct]))
      · cases hp
  | sterge x =>
    simp only [pas] at hp; split at hp
    · cases hp
    · cases hp; intro c hc; exact hJ c (List.mem_filter.mp hc).1
  | sablon rol reg =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hJ
    · cases hp
  | rutare t o =>
    simp only [pas] at hp; split at hp
    · cases hp; exact hJ
    · cases hp
  | continua => simp only [pas] at hp; cases hp; exact hJ
  | necunoscuta => simp [pas] at hp


theorem aplicaAcc_atins {rf : Nat → Bool} {C0 : List Nod} {T : List Nat} :
    ∀ (A : List Actiune) (s s' : Acc), (∀ c ∈ s.1, c ∈ C0 ∨ c.id ∈ T) → (∀ b ∈ A, ∀ y ∈ atinseAct b, y ∈ T) →
      aplicaAcc rf s A = some s' → ∀ c ∈ s'.1, c ∈ C0 ∨ c.id ∈ T := by
  intro A
  induction A with
  | nil => intro s s' hJ _ h; simp [aplicaAcc] at h; subst h; exact hJ
  | cons a r ih =>
    intro s s' hJ hT h
    simp only [aplicaAcc] at h
    cases hp : pas rf s a with
    | none => simp [hp] at h
    | some s1 =>
      simp only [hp, Option.bind_some] at h
      exact ih s1 s' (pas_atins hJ (hT a (List.mem_cons_self ..)) hp)
        (fun b hb => hT b (List.mem_cons_of_mem _ hb)) h

theorem nodIncl_ap {ap ap' : List Nat} {c p : Nod} (h : nodIncl ap c p) (hag : ∀ g ∈ c.agenti.getD [], g ∈ ap') :
    nodIncl ap' c p := by
  obtain ⟨a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, _, a12⟩ := h
  exact ⟨a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, hag, a12⟩

theorem nodIncl_refl {ap : List Nat} {c : Nod} (hag : ∀ g ∈ c.agenti.getD [], g ∈ ap) : nodIncl ap c c :=
  ⟨rfl, rfl, rfl, rfl, rfl, rfl, Or.inr rfl, Int.le_refl _, id, id, hag, fun _ hd => hd⟩

/-- **După aprobarea umană invariantul `C ⊑ P'` e restabilit.** `P'` = planul autorizat actualizat cu nodurile
atinse (și cu agenții autorizați, care doar cresc). Singura ipoteză în plus: id-urile nodurilor din `C'` sunt unice
(în Python sunt chei de dicționar). Fără `agentiExtra` ar fi trebuit și „aprobarea nu scoate agenți din plan”. -/
theorem aprobare_restabileste (cfg : Cfg) (P : PlanAutorizat) (C C' : Stare) (A : List Actiune)
    (hC : C ⊑ P) (ha : aplica cfg C A = some C')
    (hu : ∀ c ∈ C'.noduri, ∀ d ∈ C'.noduri, c.id = d.id → c = d) :
    C' ⊑ actualizeazaPlan P A C' := by
  have hJ : ∀ c ∈ C'.noduri, c ∈ C.noduri ∨ c.id ∈ atinse A := by
    obtain ⟨tot, r, hacc, hC'⟩ := aplica_some ha
    subst hC'
    exact aplicaAcc_atins (C0 := C.noduri) (T := atinse A) A (C.noduri, []) (tot, r)
      (fun c hc => Or.inl hc) (fun b hb y hy => by
        unfold atinse; rw [List.mem_flatMap]; exact ⟨b, hb, hy⟩) hacc
  have hmono : ∀ g, g ∈ agentiAut P → g ∈ agentiAut (actualizeazaPlan P A C') := by
    intro g hg
    unfold agentiAut
    rw [List.mem_append]
    exact Or.inr (by show g ∈ agentiAut P ++ agentiPlan _; exact List.mem_append.mpr (Or.inl hg))
  have hlanes : ∀ t g, g ∈ C'.lant t → g ∈ agentiAut (actualizeazaPlan P A C') ∨
      g ∈ (actualizeazaPlan P A C').lanes t := by
    intro t g hg
    exact Or.inr hg
  refine ⟨?_, hlanes, fun t g hg => hg⟩
  intro c hc
  obtain ⟨noi, hnoi⟩ : ∃ noi, noi = C'.noduri.filter (fun n => (atinse A).contains n.id) := ⟨_, rfl⟩
  have hmem : ∀ n ∈ noi, n ∈ C'.noduri ∧ n.id ∈ atinse A := by
    intro n hn
    rw [hnoi, List.mem_filter] at hn
    exact ⟨hn.1, by simpa using hn.2⟩
  have hP' : (actualizeazaPlan P A C').noduri = noi ++ P.noduri.filter (fun p => !(atinse A).contains p.id) := by
    rw [hnoi]; rfl
  by_cases hid : c.id ∈ atinse A
  · -- nod atins: în P' e chiar el
    have hcn : c ∈ noi := by
      rw [hnoi, List.mem_filter]; exact ⟨hc, by simpa using hid⟩
    have hf : (actualizeazaPlan P A C').noduri.find? (fun n => n.id == c.id) = some c := by
      rw [hP', List.find?_append]
      have hs : noi.find? (fun n => n.id == c.id) = some c := by
        have hsome : (noi.find? (fun n => n.id == c.id)).isSome = true :=
          List.find?_isSome.mpr ⟨c, hcn, by simp⟩
        obtain ⟨d, hd⟩ := Option.isSome_iff_exists.mp hsome
        have hdm := List.mem_of_find?_eq_some hd
        have hdid : d.id = c.id := by simpa using List.find?_some hd
        have hdC : d ∈ C'.noduri := (hmem d hdm).1
        rw [hd, hu d hdC c hc hdid]
      rw [hs]; rfl
    refine Or.inl ⟨c, hf, nodIncl_refl ?_⟩
    intro g hg
    unfold agentiAut
    rw [List.mem_append, hP']
    unfold agentiPlan
    rw [List.mem_flatMap]
    exact Or.inl ⟨c, List.mem_append.mpr (Or.inl hcn), hg⟩
  · -- nod neatins: e în C, deci are un `p` în P, care rămâne în P'
    have hcC : c ∈ C.noduri := by
      rcases hJ c hc with h | h
      · exact h
      · exact absurd h hid
    have hkeep : ∀ a : Nod, a.id = c.id → (!(atinse A).contains a.id) = true := by
      intro a ha
      rw [ha]
      simpa using hid
    rcases hC.1 c hcC with ⟨p, hp, hinc⟩ | hl
    · have hf : (actualizeazaPlan P A C').noduri.find? (fun n => n.id == c.id) = some p := by
        rw [hP', List.find?_append]
        have hn : noi.find? (fun n => n.id == c.id) = none := by
          rw [List.find?_eq_none]
          intro n hn hnid
          have : n.id ∈ atinse A := (hmem n hn).2
          have hnc : n.id = c.id := by simpa using hnid
          rw [hnc] at this
          exact hid this
        rw [hn, List.find?_filter]
        have hfun : (fun a : Nod => decide ((!(atinse A).contains a.id) = true ∧ (a.id == c.id) = true))
            = (fun a : Nod => a.id == c.id) := by
          funext a
          by_cases h : (a.id == c.id) = true
          · have h2 : a.id = c.id := by simpa using h
            simp [h]
            rw [h2]
            exact hid
          · simp [h]
        rw [hfun, hp]; rfl
      refine Or.inl ⟨p, hf, nodIncl_ap hinc ?_⟩
      intro g hg
      exact hmono g (hinc.2.2.2.2.2.2.2.2.2.2.1 g hg)
    · refine Or.inr ⟨?_, ?_, fun g hg => hmono g (hl.2.2.1 g hg), hl.2.2.2.1, hl.2.2.2.2.1, hl.2.2.2.2.2⟩
      · rw [hP', List.any_eq_false]
        intro a ha
        rcases List.mem_append.mp ha with ha | ha
        · have : a.id ∈ atinse A := (hmem a ha).2
          intro hb
          have : a.id = c.id := by simpa using hb
          exact hid (by rw [← this]; exact ‹a.id ∈ atinse A›)
        · have ha' := List.mem_filter.mp ha
          intro hb
          exact List.any_eq_false.mp hl.1 a ha'.1 hb
      · intro o ho
        rcases hl.2.1 o ho with h | h
        · exact Or.inl h
        · exact Or.inr (List.mem_append.mpr (Or.inr (List.mem_append.mpr (Or.inl h))))


/-! ## Alte teoreme -/

/-- Valoarea cheii `rulare.aprobare_meta` din YAML: boolean sau altceva (șir, număr...). -/
inductive Val where
  | bool (b : Bool)
  | alt
  deriving DecidableEq, Repr

/-- py: `self.aprobare_meta = r.get("aprobare_meta", self.aprobare)`; dacă nu e `bool` -> `ValueError` (`none`). -/
def citesteAprobareMeta (r : Option Val) (aprobare : Bool) : Option Bool :=
  match r with
  | none => some aprobare
  | some (.bool b) => some b
  | some .alt => none

/-- **Cu `aprobare_meta` oprită nu se cere nimic** (comportamentul modului `auto`), oricare ar fi planul și acțiunile. -/
theorem oprita_nu_cere (P : Option PlanAutorizat) (lant : Nat → List Nat) (A : List Actiune) :
    motiveCuGarda false P lant A = [] := by
  cases P <;> rfl

/-- Fără plan autorizat încă (`plan is None`) garda nu cere nimic. -/
theorem fara_plan_nu_cere (am : Bool) (lant : Nat → List Nat) (A : List Actiune) :
    motiveCuGarda am none lant A = [] := by
  cases am <;> rfl

/-- Modul `auto` (fără aprobarea grafului, `aprobare_meta` necitit) dă garda oprită. -/
theorem auto_garda_oprita : citesteAprobareMeta none false = some false := rfl

theorem aprobare_meta_explicita (b aprobare : Bool) : citesteAprobareMeta (some (.bool b)) aprobare = some b := rfl

/-- Un `aprobare_meta` care nu e boolean (de ex. șirul `"false"`) e respins, nu citit ca adevărat. -/
theorem aprobare_meta_nebooleana (aprobare : Bool) : citesteAprobareMeta (some .alt) aprobare = none := rfl

/-- Cu aprobarea grafului pornită și `aprobare_meta` necitit, garda e pornită. -/
theorem aprobare_implica_garda : citesteAprobareMeta none true = some true := rfl

/-- **`reia` fără câmpuri noi nu cere aprobare**, oricare ar fi nodul (nici măcar la `escaladare: false`: aprobarea se
cere doar când acțiunea conține `escaladare` și o repornește). -/
theorem reia_fara_campuri (P : PlanAutorizat) (lant : Nat → List Nat) (x : Nat) :
    motiveActiune P lant (.reia x {}) = [] := by
  simp [motiveActiune, motivCampuri]

/-- `modifica` fără câmpuri: la fel ca `reia`. -/
theorem modifica_fara_campuri (P : PlanAutorizat) (lant : Nat → List Nat) (x : Nat) :
    motiveActiune P lant (.modifica x {}) = [] := by
  simp [motiveActiune, motivCampuri]

/-- Câmpurile libere (`brief`, `max_iter`, `intrari`, `resurse`) nu cer aprobare nici pe un nod cu
`escaladare: false`. -/
theorem campuri_libere_nu_cer (P : PlanAutorizat) (lant : Nat → List Nat) (x b : Nat) (m : Option Nat)
    (i r : List Nat) :
    motiveActiune P lant (.reia x { brief := some b, max_iter := some m, intrari := some i, resurse := some r }) = [] := by
  simp [motiveActiune, motivCampuri]

/-- **Brief cu date personale refuzat.** Un `reia`/`modifica` care aduce un brief cu date personale (`cfg.rf b`)
nu se aplică (`ValueError`: graful rămâne neschimbat); la fel un nod nou cu un astfel de brief. Cu
`permite_date_personale` `cfg.rf` e `fun _ => false`. -/
theorem brief_refuzat_reia (cfg : Cfg) (S : Stare) (x b : Nat) (c : Campuri) (hb : c.brief = some b)
    (hr : cfg.rf b = true) : aplica cfg S [.reia x c] = none := by
  simp [aplica, aplicaAcc, pas, campuriOk, hb, hr]

theorem brief_refuzat_nod_nou (cfg : Cfg) (S : Stare) (n : Nod) (ns : List Nod) (hr : cfg.rf n.brief = true) :
    aplica cfg S [.adauga (n :: ns)] = none := by
  simp [aplica, aplicaAcc, pas, adaugaNoduri, hr]

/-- `null` unde se așteaptă listă (`agenti`, `iesiri`, `protejat`) refuză acțiunea. -/
theorem null_in_lista_refuzat (cfg : Cfg) (S : Stare) (x : Nat) (c : Campuri) (h : c.agenti = some none) :
    aplica cfg S [.reia x c] = none := by
  simp [aplica, aplicaAcc, pas, campuriOk, h]

/-- `continua` nu cere niciodată aprobare; `sterge` pe un nod care nu e în plan (de ex. adăugat de Meta), nici;
`sablon` fără scriere directă sau cu regulă goală, nici. -/
theorem continua_sablon_sterge_libere (P : PlanAutorizat) (lant : Nat → List Nat) (r reg x : Nat)
    (hx : P.noduri.any (fun n => n.id == x) = false) (hs : P.direct = false ∨ reg = 0) :
    motiveActiune P lant .continua = [] ∧ motiveActiune P lant (.sablon r reg) = [] ∧
      motiveActiune P lant (.sterge x) = [] := by
  refine ⟨rfl, ?_, ?_⟩
  · rcases hs with h | h <;> simp [motiveActiune, h]
  · simp [motiveActiune, hx]

/-- **`sterge` pe un nod din plan cere aprobare.** -/
theorem sterge_din_plan_cere (P : PlanAutorizat) (lant : Nat → List Nat) (x : Nat)
    (hx : P.noduri.any (fun n => n.id == x) = true) : motiveActiune P lant (.sterge x) = [Motiv.stergeNod x] := by
  simp [motiveActiune, hx]

/-- **`sablon` cu scriere directă în graf/templates cere aprobare** (regula nu e goală). -/
theorem sablon_direct_cere (P : PlanAutorizat) (lant : Nat → List Nat) (rol reg : Nat) (hd : P.direct = true)
    (hr : reg ≠ 0) : motiveActiune P lant (.sablon rol reg) = [Motiv.sablonDirect rol] := by
  simp [motiveActiune, hd, hr]

/-- Regula cu date personale (`cfg.rf`) nu se scrie: `sablon` refuzat (`ValueError`). -/
theorem sablon_cu_date_personale_refuzat (cfg : Cfg) (S : Stare) (rol reg : Nat) (hr : cfg.rf reg = true) :
    aplica cfg S [.sablon rol reg] = none := by
  simp [aplica, aplicaAcc, pas, hr]

/-- **Un nod nou cu risc cere aprobare**: cu un agent neautorizat, un `planner`, `critic` ≤ 0, `fara_verificare`,
ieșiri care nu sunt sub `_graf/` nici în plan, sau un id care e deja în plan. -/
theorem adauga_cu_risc_cere (P : PlanAutorizat) (lant : Nat → List Nat) (n : Nod)
    (h : nodFaraRisc P [] n = false) :
    motiveActiune P lant (.adauga [n]) = [Motiv.nodNou n.id] := by
  simp [motiveActiune, h]

/-- **Un nod nou fără risc nu cere aprobare** (`adauga` și `imparte`: la `imparte`, cu ieșirile nodului împărțit). -/
theorem adauga_fara_risc_liber (P : PlanAutorizat) (lant : Nat → List Nat) (n : Nod)
    (h : nodFaraRisc P [] n = true) :
    motiveActiune P lant (.adauga [n]) = [] := by
  simp [motiveActiune, h]

theorem imparte_fara_risc_liber (P : PlanAutorizat) (lant : Nat → List Nat) (x : Nat) (n : Nod)
    (h : nodFaraRisc P ((nodulDin P.noduri x).iesiri.getD []) n = true) :
    motiveActiune P lant (.imparte x [n] {}) = [] := by
  simp [motiveActiune, h, motivCampuri]

/-- **Dependențe.** O acțiune care păstrează toate dependențele din plan nu cere nimic pentru `depinde_de`;
adăugarea de dependențe e liberă. -/
theorem dependente_adaugate_libere (ap : List Nat) (x : Nat) (p : Nod) (v : List Nat)
    (h : ∀ d ∈ p.depinde_de, d ∈ v) :
    motivCampuri ap x p { depinde_de := some v } = [] := by
  simp only [motivCampuri]
  have : ¬ ∃ d ∈ p.depinde_de, d ∉ v := fun ⟨d, hd, hn⟩ => hn (h d hd)
  simp [this]

/-! ## Limite și observații (decise; nu se repară)

  * `sablon`: scrierea directă în graf/templates (`max_reguli_meta > 0`) cere aprobare, textul trece prin detector;
    ce merge în `reguli_propuse.md` rămâne liber (e doar o propunere).
  * Garda pe agenți e globală, ca în README: `modifica` poate da unui nod `doar` orice agent din plan (primul
    `example` de mai jos). Garda pe lanțuri compară mulțimi: ordinea nu e autoritate.
  * `escaladare`: aprobarea se cere doar când acțiunea conține `escaladare` și o repornește
    (`reia_escaladare_true_cere`); un `reia` fără acel câmp nu cere nimic (`reia_fara_campuri`).
  * Înainte să existe `plan_autorizat` (`plan is None`) garda nu cere nimic; azi planul e setat înainte de orice
    apel Meta (`fara_plan_nu_cere`).
-/

private def nodX : Nod := { id := 1, agenti := some [1] }
private def nodY : Nod := { id := 2, agenti := some [2] }
private def nodYg : Nod := { id := 2, agenti := some [1] }  -- `y` a primit agentul lui `x` (permis: agentul e în plan)
private def pl (ns : List Nod) : PlanAutorizat := { noduri := ns, lanes := fun _ => [] }
private def planXY : PlanAutorizat := pl [nodX, nodY]
private def curentXY : Stare := { noduri := [nodX, nodYg], lant := fun _ => [] }
private def reiaXaJ : List Actiune := [.reia 1 { agenti := some (some [2]) }]

/-- Garda e globală pe mulțimea de agenți: `y` poate primi agentul lui `x` fără aprobare. -/
example : motive planXY curentXY.lant [.modifica 2 { agenti := some (some [1]) }] = [] := by decide

/-- Contraexemplul pierderii de agenți (reparat): aprobarea care mută agentul 1 din `x` scoate agentul din nodurile
planului, dar el rămâne în mulțimea autorizată (`agentiExtra`), deci `y` nu cere iar aprobare. -/
example :
    let P' := actualizeazaPlan planXY reiaXaJ { noduri := [{ nodX with agenti := some [2] }, nodYg], lant := fun _ => [] }
    1 ∉ agentiPlan P'.noduri ∧ 1 ∈ agentiAut P' := by decide

/-- `reia` pe un nod cu `escaladare: false` repornește escaladarea doar dacă acțiunea conține `escaladare` și nu
o lasă `false`: cu `escaladare: true` cere aprobare, fără câmpul (sau cu `false`) nu. -/
theorem reia_escaladare_true_cere :
    motiveActiune (pl [{ id := 1, escaladare := some false }]) (fun _ => [])
      (.reia 1 { escaladare := some (some true) }) = [Motiv.escaladareRepornita 1] := by
  decide

example : motiveActiune (pl [{ id := 1, escaladare := some false }]) (fun _ => [])
    (.reia 1 { escaladare := some (some false), brief := some 3 }) = [] := by decide

/-- `sterge` urmat de `adauga` cu același id nu ocolește garda: ambele cer. -/
example : motive (pl [nodX]) (fun _ => []) [.sterge 1, .adauga [{ id := 1, agenti := some [9] }]] = [Motiv.stergeNod 1, Motiv.nodNou 1] := by decide

/-- `rutare` cu un agent din afara planului și a lanțului curent cere aprobare. -/
example : motive (pl [nodX]) (fun _ => [5]) [.rutare 1 [5, 7]] = [Motiv.rutare 1 [7]] := by decide

/-- `rutare` cu agenți din plan sau din lanțul curent nu cere nimic. -/
example : motive (pl [nodX]) (fun _ => [5]) [.rutare 1 [5, 1]] = [] := by decide

/-- `imparte` cu un nod nou cu risc (agent neautorizat) cere aprobare; fără risc, nu. -/
example : motive (pl [nodX]) (fun _ => []) [.imparte 1 [{ id := 3, agenti := some [9] }] {}] = [Motiv.nodNou 3] := by decide
example : motive (pl [nodX]) (fun _ => []) [.imparte 1 [{ id := 3, iesiri := some [100] }] {}] = [] := by decide

/-- Nod nou: ieșirile sub `_graf/` (cod ≥ 100) sau din plan sunt libere; o ieșire nouă, un `planner`, `critic: 0`,
`fara_verificare` sau un id din plan cer. -/
private def nodO : Nod := { id := 1, agenti := some [1], iesiri := some [5] }
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [100, 150], agenti := some [1] }]] = [] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [5] }]] = [Motiv.nodNou 2] := by decide
/-- Ieșire în `_graf/`, dar în afara dosarului propriu (cod ≥ 200): risc. -/
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [200] }]] = [Motiv.nodNou 2] := by decide
/-- `verificare` (comandă shell) și celelalte chei în afara listei sigure: risc. -/
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, verificare := some 1 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, protejat := some [1] }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, doar := true }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, escaladare := some false }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, formal := some true }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [6] }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, tip := some 4 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, critic := some 0 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [100], critic := some 1 }]] = [] := by decide
/-- Fără ieșiri (scrieri fără dosar verificat), `critic` peste 3 sau `max_iter` în afara 1..8: risc. -/
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [100], critic := some 4 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [100], max_iter := some 9 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [100], max_iter := some 0 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [100], max_iter := some 8 }]] = [] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, fv := 3 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 1 }]] = [Motiv.nodNou 1] := by decide
/-- `cod` (1) ar porni verificarea formală implicită (cod scris de agenți, rulat în procesul runner-ului): risc;
mecanic (0) și continut (2): liber. -/
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, tip := some 1 }]] = [Motiv.nodNou 2] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, tip := some 0, iesiri := some [100] }]] = [] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, tip := some 2, iesiri := some [100] }]] = [] := by decide
/-- Id rezervat (`_n…`, cod ≥ 2000) sau egal la `casefold` cu al unui nod din plan (`N1` ~ `n1`, cod 1001 ~ 1): risc. -/
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2002 }]] = [Motiv.nodNou 2002] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 1001 }]] = [Motiv.nodNou 1001] := by decide
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 1002, iesiri := some [100] }]] = [] := by decide
/-- Căile cu `\\`, `~`, `:` sau absolute (cod ≥ 200 în vectori) nu sunt în dosarul propriu: risc (cod 300 ca 200). -/
example : motive (pl [nodO]) (fun _ => []) [.adauga [{ id := 2, iesiri := some [300] }]] = [Motiv.nodNou 2] := by decide
/-- **Activarea lui `formal` cere aprobare** (nu doar dezactivarea): cod scris de agenți rulat de runner. -/
theorem formal_activat_cere (P : PlanAutorizat) (lant : Nat → List Nat) (x : Nat) (p : Nod) (ap : List Nat)
    (hf : p.formal ≠ some true) :
    motivCampuri ap x p { formal := some (some true) } = [Motiv.formalActivat x] := by
  simp [motivCampuri, hf]
example : motive (pl [{ id := 1, formal := some false }]) (fun _ => []) [.reia 1 { formal := some (some true) }]
    = [Motiv.formalActivat 1] := by decide
example : motive (pl [{ id := 1, formal := some true }]) (fun _ => []) [.reia 1 { formal := some (some true) }] = [] := by decide
example : motive (pl [{ id := 1 }]) (fun _ => []) [.reia 1 { formal := some (some false) }] = [] := by decide
/-- La `imparte` contează doar ieșirile nodului împărțit, nu ale altor noduri din plan. -/
example : motive (pl [nodO, { id := 7, iesiri := some [8] }]) (fun _ => [])
    [.imparte 1 [{ id := 2, iesiri := some [8] }] {}] = [Motiv.nodNou 2] := by decide

/-- Scoaterea unei dependențe din plan cere aprobare; adăugarea, nu. -/
example : motive (pl [{ id := 2, depinde_de := [1] }]) (fun _ => []) [.reia 2 { depinde_de := some [] }]
    = [Motiv.depScoase 2] := by decide
example : motive (pl [{ id := 2, depinde_de := [1] }]) (fun _ => []) [.reia 2 { depinde_de := some [1, 3] }] = [] := by decide

/-- `reia` și `sterge` pe același nod în aceeași intervenție: nodul dispare, rezultatul e unul singur (în Python
`aplica_meta` e atomic: nimic nu rămâne pe jumătate aplicat). -/
example : ((aplica ⟨fun _ => [], fun _ => false⟩ curentXY [.reia 2 {}, .sterge 2]).map (·.noduri.map (·.id))) = some [1] := by
  decide

/-- Un ciclu sau o dependență spre un nod inexistent refuză întreaga intervenție. -/
example : (aplica ⟨fun _ => [], fun _ => false⟩ curentXY [.reia 1 { depinde_de := some [2] },
    .reia 2 { depinde_de := some [1] }]).isNone = true := by decide
example : (aplica ⟨fun _ => [], fun _ => false⟩ curentXY [.reia 1 { depinde_de := some [7] }]).isNone = true := by decide

/-- `rutare` care scoate un agent din lanțul curent cere aprobare (la orice rol); reordonarea nu. -/
example : motive (pl [nodX]) (fun _ => [1, 5]) [.rutare 1 [1]] = [Motiv.rutareScoase 1 [5]] := by decide
example : motive (pl [nodX]) (fun _ => [1, 5]) [.rutare 1 [5, 1]] = [] := by decide
/-- `ordine: []` readuce lanțul din config: cere doar dacă acesta nu include lanțul curent. -/
example : motive { pl [nodX] with cfgLanes := fun _ => [1, 5, 7] } (fun _ => [1, 5]) [.rutare 1 []]
    = [Motiv.rutare 1 [7]] := by decide
example : motive { pl [nodX] with cfgLanes := fun _ => [1, 5] } (fun _ => [1, 5]) [.rutare 1 []] = [] := by decide
example : motive { pl [nodX] with cfgLanes := fun _ => [1] } (fun _ => [1, 5]) [.rutare 1 []]
    = [Motiv.rutareScoase 1 [5]] := by decide

end Superboris.GardaMeta
