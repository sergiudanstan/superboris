import Superboris.Graf
import Std.Data.HashSet

/-!
Vectori de test pentru `Superboris.Graf`: cazuri generate determinist (PRNG fix), fiecare cu verdictul
modelului Lean. `lake exe vectori_graf > vectori/graf.json`; `graf/tests/test_lean_graf.py` cere ca
funcțiile din `graf.py` să dea același verdict, fără Lean.

Fișierul e un obiect cu patru liste (`a`, `b`, `c1`, `c2`), cazuri duplicate scoase, în formă compactă:
* `a`: `[activ, [nod…], ok]`; nodul: `{"t":tip,"o":iesiri,"v":verificare,"f":fara_verificare}`, id-ul = `n<index>`,
  cheile lipsă = absente;
* `b`: `[[nod…], nid, start|null, nesigur|null]`; nodul: `[deps, status|null, final|null, izolat, copie]`
  (indecși de noduri, timpi în secunde);
* `c1`: `[areIesiri, start, pana|null, areIgnora, mt, filtru, inIesiri, ignorat|null, raportat, ignora_nou|null, deBuilder, inVecin, inceputVecin|null, finalVecin|null]`
  (booleeni 0/1; timpii sunt indecși în ms = 100000 + 250·i; filtru 0..3 = nu, ds, log, pyc);
* `c2`: `[strict, copie, gitOk, startA, nodB, afara, verdict]`; `afara` = cifre 2·laStart+identic (existent la SHA-ul
  de la start, identic cu el), verdict `r`/`p`/`i`
  (respins / raportat / ignorat).
-/
open Superboris.Graf

instance : Inhabited Tip := ⟨.cod⟩
instance : Inhabited Motiv := ⟨.lipsa⟩
instance : Inhabited Stare := ⟨.lipsa⟩

structure Rng where
  s : UInt64

def Rng.next (r : Rng) : Rng × Nat :=
  let s := r.s * 6364136223846793005 + 1442695040888963407
  (⟨s⟩, (s >>> 33).toNat)

abbrev G := StateM Rng

def rnd (n : Nat) : G Nat := do
  let r ← get
  let (r', v) := r.next
  set r'
  pure (v % n)

def pickA {α : Type} [Inhabited α] (a : Array α) : G α := do
  let i ← rnd a.size
  pure a[i]!

def chance (p : Nat) : G Bool := do pure ((← rnd 100) < p)

def jb (b : Bool) : String := if b then "true" else "false"
def jo (o : Option Nat) : String := match o with | none => "null" | some n => toString n
def jl (xs : List String) : String := "[" ++ ",".intercalate xs ++ "]"
def js (s : String) : String := "\"" ++ s ++ "\""

/-! ### A. verificare_obligatorie -/

def tipNume : Tip → String
  | .mecanic => "mecanic" | .cod => "cod" | .continut => "continut" | .critic => "critic"
  | .planner => "planner" | .judecata => "judecata" | .metaAg => "meta" | .analiza => "analiza"

def tipuri : List Tip := [.mecanic, .cod, .continut, .critic, .planner, .judecata, .metaAg, .analiza]

/-- Ieșiri în `_graf` (după `norm`, față de `$GD` = folderul `_graf` al rulării) și în afara lui. -/
def inGraf : Array String :=
  #["_graf", "_graf/", "_graf/plan.md", "./_graf/raport.md", "$GD/x.md", "_GRAF/a.md", "_graf/sub/b.txt"]
def inAfara : Array String :=
  #["a.txt", "src/", "./out/b.txt", "_grafx/a.md", "_graf_vechi", "x/_graf/y", "$DIR/a.txt", ".", "*.py"]
def verT : Array String := #["\"true\"", "\"pytest -q\"", "\"  \"", "[\"echo\"]"]
def verF : Array (Option String) := #[none, some "\"\"", some "null", some "[]", some "0", some "false"]

def profile : List (List Bool) := [[], [true], [false], [true, false], [false, true], [true, true]]

def reprMotiv : Motiv → G (Option String)
  | .lipsa => pickA #[none, some "null"]
  | .text true => do pure (some (← pickA #["\"motiv\"", "\" x \""]))
  | .text false => do pure (some (← pickA #["\"\"", "\"  \"", "\"\\t\""]))
  | .altceva => do pure (some (← pickA #["5", "false", "0", "[]", "[\"x\"]", "true"]))

/-- Un nod ca JSON (cu reprezentări concrete alese la întâmplare) și modelul lui. -/
def genNod (id : Nat) (t : Tip) (ies : List Bool) (ver : Bool) (m : Motiv) : G (String × NodV) := do
  let mut reprs : List String := []
  for b in ies do
    reprs := reprs ++ [js (← pickA (if b then inGraf else inAfara))]
  if (← chance 15) then reprs := reprs ++ [js ""]     -- `lista` lasă la o parte șirurile goale
  let iesiriJ ←
    if reprs.length == 1 && (← chance 40) then pure (some (reprs.head!))
    else if reprs.isEmpty then pickA #[none, some "[]", some "null"]
    else pure (some (jl reprs))
  let verJ ← if ver then pure (some (← pickA verT)) else pickA verF
  let motJ ← reprMotiv m
  let tipJ := if t == .mecanic && (← chance 30) then [] else [("tip", js (tipNume t))]
  let _ := id
  let tipJ := tipJ.map (fun (_, v) => ("t", v))
  let campuri :=
    tipJ ++
    (match iesiriJ with | some j => [("o", j)] | none => []) ++
    (match verJ with | some j => [("v", j)] | none => []) ++
    (match motJ with | some j => [("f", j)] | none => [])
  let j := "{" ++ ",".intercalate (campuri.map (fun (k, v) => js k ++ ":" ++ v)) ++ "}"
  pure (j, ⟨t, ies, ver, m⟩)

def b01 (b : Bool) : String := if b then "1" else "0"

def caseA (activ : Bool) (noduri : List (String × NodV)) : String :=
  "[" ++ b01 activ ++ "," ++ jl (noduri.map (·.1)) ++ "," ++ b01 (acceptaGraf activ (noduri.map (·.2))) ++ "]"

def motive : List Motiv := [.lipsa, .text true, .text false, .altceva]

def genA : G (List String) := do
  let mut out : List String := []
  for t in tipuri do
    for ies in profile do
      for ver in [true, false] do
        for m in motive do
          out := out ++ [caseA true [← genNod 0 t ies ver m]]
  for t in tipuri do                       -- opțiunea oprită: totul acceptat
    for m in motive do
      out := out ++ [caseA false [← genNod 0 t [false] false m]]
  for _ in [0:150] do
    let k := 2 + (← rnd 2)
    let mut ns : List (String × NodV) := []
    for i in [0:k] do
      let t ← pickA tipuri.toArray
      let ies ← pickA profile.toArray
      let ver ← chance 50
      let m ← pickA motive.toArray
      ns := ns ++ [← genNod i t ies ver m]
    out := out ++ [caseA (← chance 85) ns]
  pure out

/-! ### B. atribuire_nesigura -/

def stareNume : Stare → Option String
  | .asteapta => some "asteapta" | .blocat => some "blocat" | .lipsa => none
  | .ruleaza => some "ruleaza" | .coordonare => some "coordonare" | .aprobat => some "aprobat"
  | .esuat => some "esuat"

def statusuri : Array Stare :=
  #[.asteapta, .blocat, .lipsa, .ruleaza, .ruleaza, .coordonare, .aprobat, .aprobat, .aprobat, .esuat]

def genNodS (i : Nat) : G NodS := do
  let mut deps : List Nat := []
  for j in [0:i] do
    if (← chance 30) then deps := deps ++ [j]
  let st ← pickA statusuri
  let fin ← if (← chance 25) then pure none else pure (some (5 + (← rnd 8)))
  let iz ← chance 15
  let co ← chance 10
  pure { id := i, deps, status := st, final := fin, izolat := iz, copie := co, sfarsitReal := none }

def nodJson (n : NodS) : String :=
  let st := match stareNume n.status with | some s => js s | none => "null"
  "[" ++ jl (n.deps.map toString) ++ "," ++ st ++ "," ++ jo n.final ++ "," ++ b01 n.izolat ++ "," ++ b01 n.copie ++ "]"

def genB : G String := do
  let n := 2 + (← rnd 5)
  let mut ns : Array NodS := #[]
  for i in [0:n] do
    ns := ns.push (← genNodS i)
  let nid ← rnd n
  let start ← if (← chance 5) then pure none else pure (some (5 + (← rnd 8)))
  let res := nesigur ns.toList nid (start.getD 0)
  pure ("[" ++ jl (ns.toList.map nodJson) ++ "," ++ toString nid ++ "," ++ jo start ++ "," ++ jo res ++ "]")

/-! ### C1. clasificarea unui fișier -/

/-- Instantele (ms) din cazurile `c1`: patru secunde, câte patru momente în fiecare. -/
def instante : Array Nat :=
  #[100000, 100250, 100500, 100750, 101000, 101250, 101500, 101750,
    102000, 102250, 102500, 102750, 103000, 103250, 103500, 103750]

def claseNume : Clasa → String
  | .fara => "fara" | .neatins => "neatins" | .artefact => "artefact" | .cunoscut => "cunoscut"
  | .iesire => "iesire" | .raportat => "raportat"

def genC1 : G String := do
  let areIesiri ← chance 95
  let start ← pickA instante
  let pana ← if (← chance 20) then pure none else pure (some (← pickA instante))
  let areIgnora ← chance 80
  let mt ← pickA instante
  let filtru ← pickA #["nu", "nu", "nu", "ds", "log", "pyc"]
  let inIesiri ← chance 30
  let ignorat ← if (← chance 40) then pure none else
    if (← chance 60) then pure (some mt) else pure (some (← pickA instante))
  let deB ← chance 25
  let f : Fis := ⟨mt, filtru != "nu", inIesiri, ignorat, deB⟩
  let inVecin ← chance 55
  let inceputVecin ← if (← chance 25) then pure none else pure (some (← pickA instante))
  let finalVecin ← if (← chance 40) then pure none else pure (some (← pickA instante))
  let (cl, nou) := clasificaCuVecin areIesiri start pana areIgnora f inVecin inceputVecin finalVecin
  let ix (t : Nat) : Nat := (t - 100000) / 250
  let ixo (o : Option Nat) : Option Nat := o.map ix
  let fi := match filtru with | "ds" => 1 | "log" => 2 | "pyc" => 3 | _ => 0
  pure ("[" ++ b01 areIesiri ++ "," ++ toString (ix start) ++ "," ++ jo (ixo pana) ++ "," ++ b01 areIgnora ++ "," ++
    toString (ix mt) ++ "," ++ toString fi ++ "," ++ b01 inIesiri ++ "," ++ jo (ixo ignorat) ++ "," ++
    b01 (cl == .raportat) ++ "," ++ jo (ixo nou) ++ "," ++ b01 deB ++ "," ++
    b01 inVecin ++ "," ++ jo (ixo inceputVecin) ++ "," ++ jo (ixo finalVecin) ++ "]")

/-! ### C2. decizia din nod() -/

def verdictNume : Verdict → String
  | .respins => "respins" | .raportat => "raportat" | .ignorat => "ignorat"

def genC2 : G String := do
  let strict ← chance 60
  let copie ← chance 25
  let gitOk ← chance 70
  let n ← pickA #[0, 1, 1, 2, 3, 4, 6, 25]
  let mut fis : List FisG := []
  for _ in [0:n] do
    fis := fis ++ [⟨← chance 50, ← chance 60⟩]
  -- nodul `a` (al deciziei, id 0) și un vecin neînrudit `b` (id 1)
  let startA := 5 + (← rnd 8)
  let st ← pickA statusuri
  let fin ← if (← chance 30) then pure none else pure (some (3 + (← rnd 12)))
  let iz ← chance 20
  let b : NodS := { id := 1, deps := [], status := st, final := fin, izolat := iz, copie := false, sfarsitReal := none }
  let a : NodS := { id := 0, deps := [], status := .ruleaza, final := none, izolat := false, copie := false,
                    sfarsitReal := none }
  let nes := (nesigur [a, b] 0 startA).isSome
  let v := verdictNume (verdictNou strict copie nes gitOk fis)
  let fj := String.join (fis.map (fun g => toString ((if g.laStart then 2 else 0) + (if g.identic then 1 else 0))))
  let vl := match verdictNou strict copie nes gitOk fis with | .respins => "r" | .raportat => "p" | .ignorat => "i"
  let _ := v
  pure ("[" ++ b01 strict ++ "," ++ b01 copie ++ "," ++ b01 gitOk ++ "," ++ toString startA ++ "," ++ nodJson b ++
    "," ++ js fj ++ "," ++ js vl ++ "]")

/-- Scoate duplicatele, păstrând prima apariție. -/
def unice (xs : List String) : List String :=
  (xs.foldl (fun (acc : Std.HashSet String × Array String) x =>
    if acc.1.contains x then acc else (acc.1.insert x, acc.2.push x)) ({}, #[])).2.toList

def genToate : G (List String × List String × List String × List String) := do
  let a ← genA
  let mut b : List String := []
  for _ in [0:420] do b := b ++ [← genB]
  let mut c1 : List String := []
  for _ in [0:1100] do c1 := c1 ++ [← genC1]
  let mut c2 : List String := []
  for _ in [0:420] do c2 := c2 ++ [← genC2]
  pure (unice a, unice b, unice c1, unice c2)

def main : IO Unit := do
  let ((a, b, c1, c2), _) := (genToate.run ⟨0x5EED_6AAF⟩)
  let parte (nume : String) (xs : List String) : String := js nume ++ ":[\n" ++ ",\n".intercalate xs ++ "\n]"
  IO.println ("{" ++ ",\n".intercalate [parte "a" a, parte "b" b, parte "c1" c1, parte "c2" c2] ++ "}")
