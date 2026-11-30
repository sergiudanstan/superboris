/-!
# Gărzile `verificare_obligatorie` și `iesiri_stricte` din `graf/scripts/graf.py`

Trei modele, fiecare cu linia Python lângă regulă:

* **A** `verificare_obligatorie`: acceptarea unui nod la `verifica_graf`.
* **B** `atribuire_nesigura`: poate fi pus pe seama unui nod o scriere în folderul comun?
  Orele din stare au precizie de o secundă (`acum()` = `isoformat(timespec="seconds")`), deci modelul
  păstrează și ora reală (milisecunde), ca să se vadă ce pierde trunchierea.
* **C** `scrieri_in_afara` + decizia din `nod()`: clasificarea unui fișier după ora modificării,
  fișierele readuse la HEAD și verdictul final (respins, raportat, ignorat).

Modelul spune ce *ar trebui* să facă codul; legătura model ↔ cod o acoperă doar testul diferențial
`graf/tests/test_lean_graf.py`, pe vectorii din `graf/lean/vectori/graf.json`.
-/
namespace Superboris.Graf

/-! ## A. `verificare_obligatorie` -/

inductive Tip | mecanic | cod | continut | critic | planner | judecata | metaAg | analiza
  deriving DecidableEq, Repr

/-- `TIPURI_FARA_VERIFICARE = ("planner", "analiza", "judecata", "critic", "meta")` (graf.py:115). -/
def scutit : Tip → Bool
  | .planner | .analiza | .judecata | .critic | .metaAg => true
  | .mecanic | .cod | .continut => false

/-- Câmpul `fara_verificare`: lipsă/`null`, text cu ceva vizibil, text gol sau doar spații, sau altceva
(număr, listă, boolean). -/
inductive Motiv | lipsa | text (nevid : Bool) | altceva
  deriving DecidableEq, Repr

/-- Un nod, cât contează pentru regulă. `iesiriInGraf[i]` = a `i`-a ieșire e în folderul `_graf`
(`iesiri_de_lucru` păstrează cele pentru care e `false`); `verificare` = valoarea câmpului e adevărată
în Python (`not n.get("verificare")` e fals; un șir de spații e deci adevărat). -/
structure NodV where
  tip : Tip
  iesiriInGraf : List Bool
  verificare : Bool
  motiv : Motiv

/-- `self.iesiri_de_lucru(n)` nevid (graf.py:2519). -/
def lucru (n : NodV) : Bool := n.iesiriInGraf.any (fun b => !b)

/-- `n.get("tip", "mecanic") not in TIPURI_FARA_VERIFICARE or self.iesiri_de_lucru(n)` (graf.py:2539-2540). -/
def cere (n : NodV) : Bool := !scutit n.tip || lucru n

/-- Corpul lui `if` din `verifica_graf` (graf.py:2541-2547); `activ` = `self.verificare_obligatorie`.
`true` = nodul nu ridică `ValueError`. -/
def acceptaNod (activ : Bool) (n : NodV) : Bool :=
  !(activ && cere n) ||
    match n.motiv with
    | .lipsa => n.verificare                 -- `not n.get("verificare") and motiv is None` → eroare
    | .text nevid => nevid                    -- motiv text: trece; text gol: eroare (2543-2544)
    | .altceva => false                       -- `motiv is not None` și nu text nevid: eroare

/-- Graful e acceptat dacă niciun nod nu ridică eroare. -/
def acceptaGraf (activ : Bool) (ns : List NodV) : Bool := ns.all (acceptaNod activ)

/-- Nodul „are verificare” în sensul cerut: comandă, motiv text nevid, sau tip scutit cu ieșiri doar în `_graf`. -/
def areVerificare (n : NodV) : Prop :=
  n.verificare = true ∨ n.motiv = .text true ∨ (scutit n.tip = true ∧ ∀ b ∈ n.iesiriInGraf, b = true)

theorem acceptaNod_implica (n : NodV) (h : acceptaNod true n = true) : areVerificare n := by
  unfold acceptaNod cere lucru at h
  unfold areVerificare
  cases hm : n.motiv with
  | lipsa =>
    rw [hm] at h
    by_cases hv : n.verificare = true
    · exact Or.inl hv
    · right; right
      simp only [hv, Bool.true_and, Bool.not_or, Bool.not_not, Bool.or_false] at h
      simp at h
      refine ⟨?_, ?_⟩
      · cases hs : scutit n.tip <;> simp_all
      · intro b hb; cases hs : scutit n.tip <;> cases b <;> simp_all
  | text nevid =>
    rw [hm] at h
    cases nevid with
    | true => exact Or.inr (Or.inl rfl)
    | false =>
      right; right
      simp at h
      refine ⟨?_, ?_⟩
      · cases hs : scutit n.tip <;> simp_all
      · intro b hb; cases hs : scutit n.tip <;> cases b <;> simp_all
  | altceva =>
    rw [hm] at h
    right; right
    simp at h
    refine ⟨?_, ?_⟩
    · cases hs : scutit n.tip <;> simp_all
    · intro b hb; cases hs : scutit n.tip <;> cases b <;> simp_all

/-- **Completitudinea**: cu opțiunea activă, un graf acceptat are în fiecare nod `verificare`, un
`fara_verificare` nevid, sau tip scutit cu toate `iesiri` în `_graf`. -/
theorem completitudine (ns : List NodV) (h : acceptaGraf true ns = true) :
    ∀ n ∈ ns, areVerificare n := by
  intro n hn
  exact acceptaNod_implica n (List.all_eq_true.mp h n hn)

/-- **Reciproca**: un nod fără niciuna dintre cele trei garanții face graful refuzat. -/
theorem reciproca (ns : List NodV) (h : ∃ n ∈ ns, ¬ areVerificare n) : acceptaGraf true ns = false := by
  obtain ⟨n, hn, hnv⟩ := h
  cases hb : acceptaGraf true ns with
  | false => rfl
  | true => exact absurd (completitudine ns hb n hn) hnv

/-- Concret: nod de lucru (`cod`) cu o ieșire de lucru, fără `verificare` și fără `fara_verificare`, e refuzat. -/
theorem nod_de_lucru_fara_nimic_refuzat (ies : List Bool) (hl : ∃ b ∈ ies, b = false) :
    acceptaNod true ⟨.cod, ies, false, .lipsa⟩ = false := by
  obtain ⟨b, hb, rfl⟩ := hl
  have : ies.any (fun b => !b) = true := List.any_eq_true.mpr ⟨false, hb, rfl⟩
  simp [acceptaNod, cere, scutit, lucru, this]

/-- Un tip scutit cu o ieșire de lucru nu ocolește regula (revizia PR #50). -/
theorem scutit_cu_iesire_de_lucru_refuzat (t : Tip) (ies : List Bool) (hl : ∃ b ∈ ies, b = false) :
    acceptaNod true ⟨t, ies, false, .lipsa⟩ = false := by
  obtain ⟨b, hb, rfl⟩ := hl
  have : ies.any (fun b => !b) = true := List.any_eq_true.mpr ⟨false, hb, rfl⟩
  simp [acceptaNod, cere, lucru, this]

/-- Un motiv gol sau care nu e text e refuzat chiar dacă nodul are `verificare`. -/
theorem motiv_invalid_refuzat (n : NodV) (hc : cere n = true) (hm : n.motiv = .text false ∨ n.motiv = .altceva) :
    acceptaNod true n = false := by
  unfold acceptaNod
  rcases hm with hm | hm <;> simp [hm, hc]

/-- Un motiv text nevid e acceptat, cu sau fără `verificare`. -/
theorem motiv_nevid_acceptat (n : NodV) (hm : n.motiv = .text true) : acceptaNod true n = true := by
  unfold acceptaNod
  simp [hm]

/-- O comandă `verificare` fără `fara_verificare` e acceptată. -/
theorem verificare_acceptata (n : NodV) (hm : n.motiv = .lipsa) (hv : n.verificare = true) :
    acceptaNod true n = true := by
  unfold acceptaNod
  simp [hm, hv]

/-- **Opțiunea oprită**: nimic nu e refuzat de regulă. -/
theorem optiune_oprita_accepta_tot (ns : List NodV) : acceptaGraf false ns = true := by
  simp [acceptaGraf, acceptaNod]

/-! ## B. `atribuire_nesigura` (graf.py:2811-2824) -/

/-- Starea unui nod: `asteapta`, `blocat` și lipsa stării sunt „încă neporniți” (graf.py:2820). -/
inductive Stare | asteapta | blocat | lipsa | ruleaza | coordonare | aprobat | esuat
  deriving DecidableEq, Repr

def asteptare : Stare → Bool
  | .asteapta | .blocat | .lipsa => true
  | .ruleaza | .coordonare | .aprobat | .esuat => false

/-- Un nod, unit între `self.noduri` (dependențele) și `self.stare["noduri"]` (restul).
`final` e `sj.get("final")`, în secunde (ora din stare are precizie de o secundă).
`sfarsitReal` (milisecunde) NU există în Python: e adevărul, ora reală a sfârșitului încercării curente;
doar teoremele îl folosesc, ca să se vadă ce garantează trunchierea la secundă. -/
structure NodS where
  id : Nat
  deps : List Nat
  status : Stare
  final : Option Nat
  izolat : Bool
  copie : Bool
  sfarsitReal : Option Nat
  deriving Repr

def directe (ns : List NodS) (i : Nat) : List Nat :=
  match ns.find? (fun m => m.id == i) with
  | some m => m.deps
  | none => []

/-- Un pas al parcurgerii din `stramosi` (graf.py:3008): adaugă dependența `d` dacă e nouă. -/
def adauga (nid : Nat) (rt : List Nat × List Nat) (d : Nat) : List Nat × List Nat :=
  if rt.1.contains d || d == nid then rt else (d :: rt.1, d :: rt.2)

def stramosiAux (ns : List NodS) (nid : Nat) : Nat → List Nat → List Nat → List Nat
  | 0, rez, _ => rez
  | _ + 1, rez, [] => rez
  | f + 1, rez, x :: tl =>
    let r := (directe ns x).foldl (adauga nid) (rez, [])
    stramosiAux ns nid f r.1 (r.2 ++ tl)

/-- `self.stramosi(nid)`: strămoșii direcți și tranzitivi, cu protecție la cicluri. Combustibilul
(numărul total de dependențe + 2) ajunge: fiecare id intră o singură dată în `rez`. -/
def stramosi (ns : List NodS) (nid : Nat) : List Nat :=
  stramosiAux ns nid ((ns.map (fun m => m.deps.length)).sum + 2) [] [nid]

/-- Corpul buclei din `atribuire_nesigura` (graf.py:2818-2823); `start` = `get("start") or ""`
(șirul gol, mai mic decât orice oră, e 0). `true` = `j` a rulat în folderul comun în fereastra lui `nid`. -/
def concurent (nid start : Nat) (j : NodS) : Bool :=
  !(j.id == nid || j.izolat || j.copie || asteptare j.status) &&
    match j.final with
    | none => true                       -- `sj.get("final") is None`: încă în lucru
    | some f => decide (start ≤ f)       -- `sj["final"] >= start`

/-- `atribuire_nesigura(nid)`: id-ul primului nod concurent (motivul), sau `none` (atribuire sigură). -/
def nesigur (ns : List NodS) (nid start : Nat) : Option Nat :=
  (ns.find? (concurent nid start)).map (·.id)

/-- Înregistrarea e fidelă: o oră `final` din stare e trunchierea sfârșitului real al încercării curente. -/
def fidel (j : NodS) : Prop :=
  ∀ f, j.final = some f → ∃ e, j.sfarsitReal = some e ∧ f = e / 1000

/-- **Corectitudinea respingerii în folderul comun** (partea B). `T` = ora reală (ms) a pornirii lui `nid`,
iar `start = T / 1000` ce ajunge în stare. Dacă `atribuire_nesigura` zice „sigur” (`none`), orice alt nod
neizolat și pornit s-a încheiat realmente înaintea lui `T`: nu se pedepsește nodul greșit.
Trunchierea la secundă nu poate pierde un nod concurent, fiindcă împărțirea la 1000 e monotonă. -/
theorem atribuire_sigura_sunt_toti_incheiati (ns : List NodS) (nid T : Nat)
    (h : nesigur ns nid (T / 1000) = none) :
    ∀ j ∈ ns, j.id ≠ nid → j.izolat = false → j.copie = false →
      asteptare j.status = false → fidel j → ∃ e, j.sfarsitReal = some e ∧ e < T := by
  intro j hj hid hiz hcop hast hf
  have hnone : ∀ x ∈ ns, ¬ concurent nid (T / 1000) x = true := by
    have := List.find?_eq_none.mp (Option.map_eq_none_iff.mp h)
    exact this
  have hc := hnone j hj
  unfold concurent at hc
  have hid' : (j.id == nid) = false := by simpa using hid
  rw [hid', hiz, hcop, hast] at hc
  cases hfin : j.final with
  | none => rw [hfin] at hc; simp at hc
  | some f =>
    rw [hfin] at hc
    simp at hc
    obtain ⟨e, he, hfe⟩ := hf f hfin
    exact ⟨e, he, by omega⟩

/-- Contrapozitivul: dacă un alt nod neizolat a fost activ în fereastra lui `nid`
(încă în lucru, sau terminat la `T` ori după), atribuirea e nesigură și `nid` nu e respins. -/
theorem nod_activ_in_fereastra_nu_se_respinge (ns : List NodS) (nid T : Nat) (j : NodS)
    (hj : j ∈ ns) (hid : j.id ≠ nid) (hiz : j.izolat = false)
    (hcop : j.copie = false) (hast : asteptare j.status = false) (hf : fidel j)
    (activ : j.sfarsitReal = none ∨ ∃ e, j.sfarsitReal = some e ∧ T ≤ e) :
    nesigur ns nid (T / 1000) ≠ none := by
  intro h
  obtain ⟨e, he, hlt⟩ := atribuire_sigura_sunt_toti_incheiati ns nid T h j hj hid hiz hcop hast hf
  rcases activ with h0 | ⟨e', he', hle⟩
  · rw [h0] at he; cases he
  · rw [he'] at he; cases he; omega

/-! ### Starea înregistrată: `final` rămas de la o încercare veche

`trece(i, "asteapta", iter=0)` (graf.py:1299, 1305, 3469, 3566) lasă `final` neatins. După `reia`/`resume`,
nodul rulează din nou cu `final` vechi, iar `atribuire_nesigura` îl socotește încheiat. -/

inductive Op | porneste | termina (e : Nat) | reseteaza

/-- Tranzițiile din `TRANZITII` (graf.py:120) văzute de `trece`. `curataFinal` = reparația: `reseteaza`
șterge și `final`. -/
def pas (curataFinal : Bool) : Op → NodS → NodS
  | .porneste, j => if j.status = .asteapta then { j with status := .ruleaza, sfarsitReal := none } else j
  | .termina e, j =>
      if j.status = .ruleaza ∨ j.status = .coordonare then
        { j with status := .aprobat, final := some (e / 1000), sfarsitReal := some e }
      else j
  | .reseteaza, j =>
      { j with status := .asteapta, sfarsitReal := none, final := if curataFinal then none else j.final }

def aplica (curataFinal : Bool) (ops : List Op) (j : NodS) : NodS := ops.foldl (fun x o => pas curataFinal o x) j

/-- Invariantul înregistrării: fidelitate, și niciun `final` pe un nod care așteaptă sau rulează. -/
def Inv (j : NodS) : Prop := fidel j ∧ ((j.status = .asteapta ∨ j.status = .ruleaza) → j.final = none)

theorem inv_pas (o : Op) (j : NodS) (h : Inv j) : Inv (pas true o j) := by
  obtain ⟨hf, hs⟩ := h
  cases o with
  | porneste =>
    by_cases hst : j.status = .asteapta
    · have hfin := hs (Or.inl hst)
      simp only [pas, hst, ite_true, Inv, fidel]
      refine ⟨?_, ?_⟩
      · intro f hf'; simp [hfin] at hf'
      · intro _; exact hfin
    · simp only [pas, hst, ite_false]; exact ⟨hf, hs⟩
  | termina e =>
    by_cases hst : j.status = .ruleaza ∨ j.status = .coordonare
    · simp only [pas, hst, ite_true, Inv, fidel]
      refine ⟨?_, ?_⟩
      · intro f hf'; exact ⟨e, rfl, by simpa using hf'.symm⟩
      · intro hh; rcases hh with hh | hh <;> cases hh
    · simp only [pas, hst, ite_false]; exact ⟨hf, hs⟩
  | reseteaza =>
    refine ⟨?_, ?_⟩
    · intro f hf'; simp [pas] at hf'
    · intro _; simp [pas]

theorem inv_aplica (ops : List Op) (j : NodS) (h : Inv j) : Inv (aplica true ops j) := by
  induction ops generalizing j with
  | nil => exact h
  | cons o rest ih => exact ih _ (inv_pas o j h)

/-- Un nod nou: `{"status": "asteapta", "iter": 0}` (graf.py:1311). -/
def nodNou (id : Nat) (deps : List Nat) : NodS :=
  { id, deps, status := .asteapta, final := none, izolat := false, copie := false, sfarsitReal := none }

theorem inv_nodNou (id : Nat) (deps : List Nat) : Inv (nodNou id deps) := by
  refine ⟨?_, ?_⟩
  · intro f hf; simp [nodNou] at hf
  · intro _; rfl

/-- Cu reparația, orice nod ajuns prin tranzițiile permise rămâne fidel: teorema de mai sus se aplică la
starea reală a oricărui nod, nu doar la una aleasă. -/
theorem stare_fidela (ops : List Op) (id : Nat) (deps : List Nat) : fidel (aplica true ops (nodNou id deps)) :=
  (inv_aplica ops _ (inv_nodNou id deps)).1

/-- **Contraexemplul (codul de dinainte de reparație)**: `j` termină la 5 s, e reluat (`reseteaza`, `final`
rămâne) și pornit din nou; `k` pornește la 10 s. Atribuirea zice „sigur”, deși `j` rulează chiar acum. -/
theorem gaura_final_vechi :
    let j := aplica false [.porneste, .termina 5000, .reseteaza, .porneste] (nodNou 0 [])
    let k := { nodNou 1 [] with status := .ruleaza }
    j.status = .ruleaza ∧ j.sfarsitReal = none ∧ nesigur [j, k] 1 10 = none := by
  decide

/-- Același scenariu cu reparația: `j` e văzut ca activ. -/
theorem final_vechi_reparat :
    let j := aplica true [.porneste, .termina 5000, .reseteaza, .porneste] (nodNou 0 [])
    let k := { nodNou 1 [] with status := .ruleaza }
    nesigur [j, k] 1 10 = some 0 := by
  decide

/-! ## C. `scrieri_in_afara` și decizia din `nod()` (graf.py:2731-2762, 3150-3175) -/

/-- Un fișier din folderul rulării, cât contează pentru clasificare. Timpii sunt în milisecunde reale.
`filtrat`: `.DS_Store`, cache sau log (`cache_sau_log`); `inIesiri`: `self.in_iesiri(rel, iesiri)`;
`ignorat`: `ignora.get(rel)`; `deBuilder`: `rel in ale_builderului`, adică fișierul a fost găsit ca scris de builder
la scanarea de dinaintea verificării. -/
structure Fis where
  mt : Nat
  filtrat : Bool
  inIesiri : Bool
  ignorat : Option Nat
  deBuilder : Bool
  deriving DecidableEq, Repr

inductive Clasa | fara | neatins | artefact | cunoscut | iesire | raportat
  deriving DecidableEq, Repr

/-- Clasificarea unui fișier (graf.py:2744-2762): întoarce clasa și noua valoare `ignora[rel]`.
`start`: ora de pornire pe care o compară codul cu `mtime`; `pana`: `some` doar dacă s-a dat `pana`;
`areIgnora`: s-a dat dicționarul `ignora`; `areIesiri`: nodul are `iesiri` (altfel întoarce `[]` pe loc). -/
def clasifica (areIesiri : Bool) (start : Nat) (pana : Option Nat) (areIgnora : Bool) (f : Fis) :
    Clasa × Option Nat :=
  if !areIesiri then (.fara, f.ignorat)                                    -- `if not lista(n.get("iesiri")): return []`
  else if f.filtrat || decide (f.mt < start) then (.neatins, f.ignorat)    -- `... and mt >= start`
  else if f.deBuilder then (if f.inIesiri then (.iesire, f.ignorat) else (.raportat, f.ignorat))
                                                                           -- `rel in ale_builderului`: rămâne al lui
  else if areIgnora && (match pana with | some p => decide (p ≤ f.mt) | none => false) then
    (.artefact, some f.mt)                                                  -- `ignora[rel] = mt; continue`
  else if areIgnora && f.ignorat == some f.mt then (.cunoscut, f.ignorat)  -- `ignora.get(rel) == mt`
  else if f.inIesiri then (.iesire, f.ignorat)                             -- `if not self.in_iesiri(...)`
  else (.raportat, f.ignorat)

/-- O ieșire vecină este plauzibilă doar când vecinul poate scrie în folderul comun și
mtime intră în fereastra înregistrată. `none` la început înseamnă că nu există o fereastră activă. -/
def iesireVecina (mt : Nat) (apartine : Bool) (inceput final : Option Nat) : Bool :=
  apartine && (match inceput with
  | none => false
  | some t => decide (t ≤ mt) && (match final with
    | none => true
    | some e => decide (mt ≤ e)))

def clasificaCuVecin (areIesiri : Bool) (start : Nat) (pana : Option Nat) (areIgnora : Bool)
    (f : Fis) (apartine : Bool) (inceput final : Option Nat) : Clasa × Option Nat :=
  let r := clasifica areIesiri start pana areIgnora f
  if r.1 == .raportat && !f.deBuilder && iesireVecina f.mt apartine inceput final then
    (.iesire, r.2)
  else r

theorem iesire_vecina_inainte_de_pornire (mt start : Nat) (final : Option Nat) (h : mt < start) :
    iesireVecina mt true (some start) final = false := by
  simp [iesireVecina, Nat.not_le.mpr h]

/-- Ora de start cum o compara codul de dinainte de reparație: din `s["start"]`, trunchiată la secundă. -/
def startVechi (T : Nat) : Nat := T / 1000 * 1000

/-- Cu ora exactă a pornirii, „modificat în nod” înseamnă exact `mt ≥ T`. -/
theorem neatins_ddaca (T : Nat) (pana : Option Nat) (ign : Bool) (f : Fis) :
    (clasifica true T pana ign f).1 = .neatins ↔ f.filtrat = true ∨ f.mt < T := by
  unfold clasifica
  by_cases h1 : f.filtrat = true <;> by_cases h2 : f.mt < T <;> simp [h1, h2]
  all_goals (repeat' split) <;> simp_all

/-- **Gaura ora-la-secundă** (codul de dinainte de reparație): fișier scris la 100,4 s, înainte ca nodul să
pornească la 100,8 s, dar în aceeași secundă: cu `start` trunchiat e clasat ca scris de nod. -/
theorem gaura_start_trunchiat :
    (clasifica true (startVechi 100800) none true ⟨100400, false, false, none, false⟩).1 = .raportat ∧
    (clasifica true 100800 none true ⟨100400, false, false, none, false⟩).1 = .neatins := by
  decide

/-- **Fișier scris doar de builder** (`mt ∈ [start, pana)`), în afara `iesiri`, cu ora diferită de a
vreunui artefact deja notat: e întotdeauna `raportat`. -/
theorem scris_de_builder_e_raportat (start p : Nat) (ign : Bool) (f : Fis)
    (h1 : f.filtrat = false) (h2 : start ≤ f.mt) (h3 : f.mt < p) (h4 : f.inIesiri = false)
    (h5 : f.ignorat ≠ some f.mt) :
    (clasifica true start (some p) ign f).1 = .raportat := by
  have h2' : ¬ f.mt < start := by omega
  have h3' : ¬ p ≤ f.mt := by omega
  have h5' : (f.ignorat == some f.mt) = false := by simpa using h5
  simp [clasifica, h1, h2', h3', h4, h5']

/-- Un fișier atins doar de comanda de verificare (`mt ≥ pana`) nu e raportat în acest apel. -/
theorem artefact_nu_e_raportat (start p : Nat) (f : Fis) (hb : f.deBuilder = false) (h : p ≤ f.mt) :
    (clasifica true start (some p) true f).1 ≠ .raportat := by
  unfold clasifica
  repeat' split
  all_goals first | omega | (simp_all; done) | (simp_all; omega)

/-- Iterațiile unui nod: `(pana, verificareaATrecut)`. Codul scanează după verificare doar când a trecut
(codul de dinainte de reparație, `fixat = false`) sau de fiecare dată când verificarea a rulat (`fixat = true`).
Rezultatul: clasa fișierului la iterațiile în care scanarea decide ceva (verificarea a trecut). -/
def iteratii (fixat : Bool) (start : Nat) : Fis → List (Nat × Bool) → List Clasa
  | _, [] => []
  | f, (p, ok) :: rest =>
    if fixat || ok then
      let r := clasifica true start (some p) true f
      (if ok then [r.1] else []) ++ iteratii fixat start { f with ignorat := r.2 } rest
    else iteratii fixat start f rest

theorem iteratii_cons (start : Nat) (f : Fis) (p : Nat) (ok : Bool) (rest : List (Nat × Bool)) :
    iteratii true start f ((p, ok) :: rest) =
      (if ok then [(clasifica true start (some p) true f).1] else []) ++
        iteratii true start { f with ignorat := (clasifica true start (some p) true f).2 } rest := by
  simp [iteratii]

/-- Fișierul e „în siguranță” față de atribuire: notat în `ignora` cu ora curentă, sau exclus din start
(filtrat ori mai vechi decât `start`). -/
def Sigur (start : Nat) (f : Fis) : Prop :=
  f.deBuilder = false ∧ (f.ignorat = some f.mt ∨ f.filtrat = true ∨ f.mt < start)

theorem sigur_nu_raportat (start p : Nat) (f : Fis) (h : Sigur start f) :
    (clasifica true start (some p) true f).1 ≠ .raportat := by
  unfold Sigur at h
  unfold clasifica
  obtain ⟨hb, h⟩ := h
  rcases h with h | h | h <;>
  · repeat' split
    all_goals first | omega | (simp_all; done) | (simp_all; omega)

theorem sigur_ramane (start p : Nat) (f : Fis) (h : Sigur start f) :
    Sigur start { f with ignorat := (clasifica true start (some p) true f).2 } := by
  unfold Sigur at h ⊢
  unfold clasifica
  obtain ⟨hb, h⟩ := h
  refine ⟨by simpa using hb, ?_⟩
  rcases h with h | h | h <;>
  · repeat' split
    all_goals first | omega | (simp_all; done) | (simp_all; omega)

theorem notat_dupa_verificare (start p : Nat) (f : Fis) (hb : f.deBuilder = false) (h : p ≤ f.mt) :
    Sigur start { f with ignorat := (clasifica true start (some p) true f).2 } := by
  unfold Sigur
  refine ⟨by simpa using hb, ?_⟩
  unfold clasifica
  repeat' split
  all_goals first | omega | (simp_all; done) | (simp_all; omega)

theorem dupa_notare (start : Nat) (f : Fis) (h : Sigur start f) :
    ∀ its : List (Nat × Bool), ∀ c ∈ iteratii true start f its, c ≠ .raportat := by
  intro its
  induction its generalizing f with
  | nil => simp [iteratii]
  | cons it rest ih =>
    obtain ⟨p, ok⟩ := it
    intro c hc
    rw [iteratii_cons] at hc
    rcases List.mem_append.mp hc with hc | hc
    · by_cases hok : ok = true
      · simp [hok] at hc; subst hc; exact sigur_nu_raportat start p f h
      · simp [hok] at hc
    · exact ih _ (sigur_ramane start p f h) c hc

/-- **Artefactele verificării, la iterațiile următoare** (cu reparația): un fișier atins doar de comanda de
verificare (`mt ≥ pana` la prima iterație, indiferent dacă verificarea a trecut) și nemodificat de atunci nu
e raportat la nicio iterație, cât timp ora nu se schimbă. -/
theorem artefact_nu_e_atribuit (start : Nat) (f : Fis) (p : Nat) (ok : Bool) (rest : List (Nat × Bool))
    (hb : f.deBuilder = false) (hp : p ≤ f.mt) : ∀ c ∈ iteratii true start f ((p, ok) :: rest), c ≠ .raportat := by
  intro c hc
  rw [iteratii_cons] at hc
  rcases List.mem_append.mp hc with hc | hc
  · by_cases hok : ok = true
    · simp [hok] at hc; subst hc; exact artefact_nu_e_raportat start p f hb hp
    · simp [hok] at hc
  · exact dupa_notare start _ (notat_dupa_verificare start p f hb hp) rest c hc

/-- **Gaura artefactului unei verificări picate** (codul de dinainte de reparație): verificarea de la
iterația 1 pică și scrie un fișier la 150 (≥ pana 100); la iterația 2 trece, nu-l rescrie, iar fișierul e
atribuit builderului. -/
theorem gaura_artefact_verificare_picata :
    iteratii false 0 ⟨150, false, false, none, false⟩ [(100, false), (200, true)] = [.raportat] := by decide

theorem artefact_verificare_picata_reparat :
    iteratii true 0 ⟨150, false, false, none, false⟩ [(100, false), (200, true)] = [.cunoscut] := by decide

/-! ### Decizia din `nod()` -/

/-- Un fișier raportat, cu ce spune git despre starea de la **pornirea nodului**: `laStart` (apare în
`git ls-tree <sha0>`) și `identic` (nu apare în `git diff --name-only <sha0>`). -/
structure FisG where
  laStart : Bool
  identic : Bool
  deriving DecidableEq, Repr

/-- `refacute = self.urmarite_git(nid, afara)[1]`: doar în folderul comun (`w != self.dir` → `(None, set())`),
dacă e folder git; un fișier urmărit și identic cu HEAD nu mai e o scriere în afara `iesiri` (graf.py:2770). -/
def refacut (gitOk copie : Bool) (g : FisG) : Bool := !copie && gitOk && g.laStart && g.identic

/-! ### Git: starea de la start, nu HEAD-ul curent -/

/-- Folderul git: `start` = arborele de la SHA-ul reținut la pornirea nodului (`none`: fără commituri sau fără
git), `head` = arborele HEAD-ului curent. Un fișier e un număr, conținutul un număr. -/
structure Git where
  start : Option (Nat → Option Nat)
  head : Nat → Option Nat

/-- `git add -A && git commit`: doar HEAD-ul se mută, starea de la start rămâne. -/
def Git.commit (g : Git) (lucru : Nat → Option Nat) : Git := { g with head := lucru }

/-- „Readus”, după reparație: existent la start și identic cu acea stare. -/
def refacutNou (g : Git) (lucru : Nat → Option Nat) (f : Nat) : Bool :=
  match g.start with
  | none => false
  | some t => match t f with
    | none => false
    | some c => lucru f == some c

/-- „Readus”, înainte de reparație: urmărit și identic cu HEAD-ul curent. -/
def refacutVechi (g : Git) (lucru : Nat → Option Nat) (f : Nat) : Bool :=
  match g.head f with
  | none => false
  | some c => lucru f == some c

theorem start_dupa_commituri (g : Git) (cs : List (Nat → Option Nat)) : (cs.foldl Git.commit g).start = g.start := by
  induction cs generalizing g with
  | nil => rfl
  | cons c rest ih => exact (ih _).trans rfl

/-- **Un fișier creat de builder după start nu poate fi „readus”**, oricâte commituri ar face. -/
theorem creat_dupa_start_nu_e_readus (g : Git) (t : Nat → Option Nat) (hs : g.start = some t)
    (cs : List (Nat → Option Nat)) (lucru : Nat → Option Nat) (f : Nat) (hnou : t f = none) :
    refacutNou (cs.foldl Git.commit g) lucru f = false := by
  unfold refacutNou
  rw [start_dupa_commituri, hs]
  simp [hnou]

/-- Fără SHA la start (nu e git, nu avea commituri), nimic nu e „readus”. -/
theorem fara_sha_nimic_readus (g : Git) (hs : g.start = none) (cs : List (Nat → Option Nat))
    (lucru : Nat → Option Nat) (f : Nat) : refacutNou (cs.foldl Git.commit g) lucru f = false := by
  unfold refacutNou
  rw [start_dupa_commituri, hs]

/-- **Gaura fișierului comis** (codul de dinainte de reparație): `stray` (fișierul 7) nu exista la start;
builderul îl scrie și îl comite; față de HEAD-ul curent e „urmărit și identic”, față de start nu. -/
theorem gaura_fisier_comis :
    let g : Git := ⟨some (fun _ => none), fun _ => none⟩
    let lucru : Nat → Option Nat := fun f => if f = 7 then some 1 else none
    let g' := g.commit lucru
    refacutVechi g' lucru 7 = true ∧ refacutNou g' lucru 7 = false := by
  decide

/-- Legătura cu modelul decizional: biții `laStart` și `identic` ai lui `FisG` sunt exact cei din git. -/
def deGit (t lucru : Nat → Option Nat) (f : Nat) : FisG := ⟨(t f).isSome, lucru f == t f⟩

theorem refacutNou_eq (g : Git) (t : Nat → Option Nat) (hs : g.start = some t) (lucru : Nat → Option Nat) (f : Nat) :
    refacutNou g lucru f = refacut true false (deGit t lucru f) := by
  unfold refacutNou refacut deGit
  rw [hs]
  cases ht : t f <;> simp [ht]

inductive Verdict | respins | raportat | ignorat
  deriving DecidableEq, Repr

/-- Verdictul asupra listei rămase după filtrare (graf.py:3152-3175): lista goală → ignorat; altfel
`respins` dacă `iesiri_stricte` și (copie sau atribuire sigură), altfel `raportat` criticilor. -/
def verdictDin (strict copie nesigurB : Bool) (r : List FisG) : Verdict :=
  if r.isEmpty then .ignorat
  else if strict && (copie || !nesigurB) then .respins
  else .raportat

/-- Verdictul cu reparația: filtrarea git se face pe lista întreagă, plafonul de 20 doar la afișare. -/
def verdictNou (strict copie nesigurB gitOk : Bool) (gasite : List FisG) : Verdict :=
  verdictDin strict copie nesigurB (gasite.filter (fun g => !refacut gitOk copie g))

/-- Codul de dinainte de reparație: `sorted(gasite)[:20]` înaintea filtrării git. -/
def verdictVechi (strict copie nesigurB gitOk : Bool) (gasite : List FisG) : Verdict :=
  verdictDin strict copie nesigurB ((gasite.take 20).filter (fun g => !refacut gitOk copie g))

/-- Fișierele raportate (graf.py:2757-2762), cu informația git, din lista fișierelor în ordinea numelor. -/
def gasite (areIesiri : Bool) (start : Nat) (pana : Option Nat) (areIgnora : Bool) (fs : List (Fis × FisG)) :
    List FisG :=
  (fs.filter (fun p => (clasifica areIesiri start pana areIgnora p.1).1 == .raportat)).map (·.2)

/-- **Opțiunea oprită** păstrează comportamentul vechi: nimic nu e respins, doar raportat (sau ignorat
când nu mai rămâne nimic). -/
theorem optiune_oprita_nu_respinge (copie nesigurB gitOk : Bool) (g : List FisG) :
    verdictNou false copie nesigurB gitOk g ≠ .respins := by
  unfold verdictNou verdictDin
  split <;> simp

theorem optiune_oprita_raporteaza (copie nesigurB gitOk : Bool) (g : List FisG) :
    verdictNou false copie nesigurB gitOk g =
      if (g.filter (fun x => !refacut gitOk copie x)).isEmpty then .ignorat else .raportat := by
  unfold verdictNou verdictDin
  split <;> simp_all

/-- Caracterizarea respingerii: `iesiri_stricte`, un fișier rămas după filtrare, și (copie sau atribuire sigură). -/
theorem respins_ddaca (strict copie nesigurB gitOk : Bool) (g : List FisG) :
    verdictNou strict copie nesigurB gitOk g = .respins ↔
      strict = true ∧ (copie = true ∨ nesigurB = false) ∧ ∃ x ∈ g, refacut gitOk copie x = false := by
  unfold verdictNou verdictDin
  constructor
  · intro h
    by_cases hr : (g.filter (fun x => !refacut gitOk copie x)).isEmpty = true
    · simp [hr] at h
    · simp only [hr, ite_false] at h
      by_cases hc : (strict && (copie || !nesigurB)) = true
      · simp at hc
        have hne : g.filter (fun x => !refacut gitOk copie x) ≠ [] := by simpa using hr
        obtain ⟨x, hx⟩ := List.exists_mem_of_ne_nil _ hne
        have := List.mem_filter.mp hx
        refine ⟨hc.1, ?_, x, this.1, by simpa using this.2⟩
        rcases hc.2 with h1 | h1
        · exact Or.inl h1
        · exact Or.inr h1
      · simp only [hc, ite_false] at h; cases h
  · rintro ⟨hs, hc, x, hx, hr⟩
    have hmem : x ∈ g.filter (fun x => !refacut gitOk copie x) := List.mem_filter.mpr ⟨hx, by simp [hr]⟩
    have hne : ¬ (g.filter (fun x => !refacut gitOk copie x)).isEmpty = true := by
      intro h; rw [List.isEmpty_iff] at h; rw [h] at hmem; cases hmem
    simp only [hne, ite_false]
    have : (strict && (copie || !nesigurB)) = true := by
      rcases hc with h1 | h1 <;> simp [hs, h1]
    simp [this]

/-- **Nimic ascuns de plafon** (cu reparația): dacă există un fișier raportat care nu e readus la HEAD, verdictul
nu e „ignorat”, oricâte fișiere ar fi. -/
theorem nu_ascunde_scrierea (strict copie nesigurB gitOk : Bool) (g : List FisG) (x : FisG)
    (hx : x ∈ g) (hr : refacut gitOk copie x = false) :
    verdictNou strict copie nesigurB gitOk g ≠ .ignorat := by
  unfold verdictNou verdictDin
  have hmem : x ∈ g.filter (fun x => !refacut gitOk copie x) := List.mem_filter.mpr ⟨hx, by simp [hr]⟩
  have hne : ¬ (g.filter (fun x => !refacut gitOk copie x)).isEmpty = true := by
    intro h; rw [List.isEmpty_iff] at h; rw [h] at hmem; cases hmem
  rw [if_neg hne]
  split <;> simp

/-- Un fișier raportat care nu exista la start (creat de builder) nu poate fi scos din raport, nici dacă e comis. -/
theorem creat_de_builder_nu_se_ascunde (strict copie nesigurB gitOk : Bool) (g : List FisG) (x : FisG)
    (hx : x ∈ g) (hl : x.laStart = false) : verdictNou strict copie nesigurB gitOk g ≠ .ignorat := by
  apply nu_ascunde_scrierea strict copie nesigurB gitOk g x hx
  simp [refacut, hl]

/-- **Gaura plafonului de 20** (codul de dinainte de reparație): 20 de fișiere urmărite și identice cu HEAD
(de exemplu după `git checkout`), urmate de un fișier străin nou: verdictul „ignorat”. -/
theorem gaura_plafon_20 :
    let curate := List.replicate 20 (⟨true, true⟩ : FisG)
    let strain : FisG := ⟨false, true⟩
    verdictVechi true false false true (curate ++ [strain]) = .ignorat ∧
    verdictNou true false false true (curate ++ [strain]) = .respins := by
  decide

/-- Scanarea de dinaintea verificării (`ale_builderului`): ce ar raporta `scrieri_in_afara` fără `pana`. -/
def dinaintea (start : Nat) (f : Fis) : Bool :=
  (clasifica true start none true { f with deBuilder := false }).1 == .raportat

/-- Un fișier deja notat ca artefact nu intră la scanarea de dinaintea verificării. -/
theorem dinaintea_nu_ia_notatul (start : Nat) (f : Fis) (h : f.ignorat = some f.mt) : dinaintea start f = false := by
  unfold dinaintea clasifica
  repeat' split
  all_goals simp_all

/-- **Fișierul builderului, rescris de verificare**: scris de builder la `f.mt ∈ [start, pana)`, în afara `iesiri`,
apoi rescris de comanda de verificare la `mt1 ≥ f.mt` (deci, în general, `≥ pana`). Scanarea de dinaintea verificării
îl prinde, iar după verificare tot e raportat. Doar fișierele pe care builderul nu le-a atins sunt artefacte
(`artefact_nu_e_atribuit`, cu `deBuilder = false`). -/
theorem rescris_ramane_al_builderului (start p mt1 : Nat) (f : Fis)
    (h1 : f.filtrat = false) (h2 : start ≤ f.mt) (h3 : f.mt < p) (h4 : f.inIesiri = false)
    (h5 : f.ignorat ≠ some f.mt) (h6 : f.mt ≤ mt1) :
    dinaintea start f = true ∧
      (clasifica true start (some p) true { f with mt := mt1, deBuilder := dinaintea start f }).1 = .raportat := by
  have h5' : (f.ignorat == some f.mt) = false := by simpa using h5
  have hd : dinaintea start f = true := by
    have h2' : ¬ f.mt < start := by omega
    simp [dinaintea, clasifica, h1, h2', h4, h5']
  refine ⟨hd, ?_⟩
  have h2'' : ¬ mt1 < start := by omega
  simp [hd, clasifica, h1, h2'', h4]

/-- **Gaura artefactului mincinos** (codul de dinainte de reparație, fără `deBuilder`): fișierul scris de builder la 150
și rescris de verificare la 300 (≥ pana 200) e clasat artefact. -/
theorem gaura_rescris_de_verificare :
    (clasifica true 0 (some 200) true ⟨300, false, false, none, false⟩).1 = .artefact ∧
    (clasifica true 0 (some 200) true ⟨300, false, false, none, true⟩).1 = .raportat := by
  decide

/-- **Un fișier scris doar de builder e raportat, cu excepția celor urmărite și identice cu HEAD**
(nu e „ignorat”). -/
theorem builder_raportat_sau_respins (start p : Nat) (ign strict copie nesigurB gitOk : Bool)
    (fs : List (Fis × FisG)) (f : Fis) (g : FisG) (hin : (f, g) ∈ fs)
    (h1 : f.filtrat = false) (h2 : start ≤ f.mt) (h3 : f.mt < p) (h4 : f.inIesiri = false)
    (h5 : f.ignorat ≠ some f.mt) (hg : refacut gitOk copie g = false) :
    verdictNou strict copie nesigurB gitOk (gasite true start (some p) ign fs) ≠ .ignorat := by
  apply nu_ascunde_scrierea strict copie nesigurB gitOk _ g _ hg
  unfold gasite
  apply List.mem_map.mpr
  refine ⟨(f, g), List.mem_filter.mpr ⟨hin, ?_⟩, rfl⟩
  simp [scris_de_builder_e_raportat start p ign f h1 h2 h3 h4 h5]

/-- Și e **respins** când `iesiri_stricte` și atribuirea e sigură (sau nodul e izolat). -/
theorem builder_respins (start p : Nat) (ign gitOk : Bool) (nesigurB copie : Bool)
    (fs : List (Fis × FisG)) (f : Fis) (g : FisG) (hin : (f, g) ∈ fs)
    (h1 : f.filtrat = false) (h2 : start ≤ f.mt) (h3 : f.mt < p) (h4 : f.inIesiri = false)
    (h5 : f.ignorat ≠ some f.mt) (hg : refacut gitOk copie g = false)
    (hs : copie = true ∨ nesigurB = false) :
    verdictNou true copie nesigurB gitOk (gasite true start (some p) ign fs) = .respins := by
  rw [respins_ddaca]
  refine ⟨rfl, hs, g, ?_, hg⟩
  unfold gasite
  apply List.mem_map.mpr
  refine ⟨(f, g), List.mem_filter.mpr ⟨hin, ?_⟩, rfl⟩
  simp [scris_de_builder_e_raportat start p ign f h1 h2 h3 h4 h5]

/-- **Corectitudinea respingerii, cap la cap**: dacă nodul `nid` e respins în folderul comun (fără copie),
atunci niciun alt nod neizolat și pornit nu a fost activ în fereastra lui (toate s-au încheiat
realmente înaintea pornirii lui `nid`). Cu copie izolată, respingerea nu depinde de alte noduri: acolo scrie doar nodul. -/
theorem respins_nu_pedepseste_gresit (strict gitOk : Bool) (g : List FisG) (ns : List NodS) (nid T : Nat)
    (h : verdictNou strict false (nesigur ns nid (T / 1000)).isSome gitOk g = .respins) :
    ∀ j ∈ ns, j.id ≠ nid → j.izolat = false → j.copie = false →
      asteptare j.status = false → fidel j → ∃ e, j.sfarsitReal = some e ∧ e < T := by
  have h' := (respins_ddaca strict false _ gitOk g).mp h
  obtain ⟨_, hc, _⟩ := h'
  have hsafe : nesigur ns nid (T / 1000) = none := by
    rcases hc with hc | hc
    · cases hc
    · simpa using hc
  exact atribuire_sigura_sunt_toti_incheiati ns nid T hsafe

end Superboris.Graf
