import Superboris.Graf

/-!
Vectori de test pentru `Superboris.Graf`: cazuri generate determinist (PRNG fix), fiecare cu verdictul
modelului Lean. `lake exe vectori_graf > vectori/graf.json`; `graf/tests/test_lean_graf.py` cere ca
funcțiile din `graf.py` să dea același verdict, fără Lean.

Tipuri de caz: `a` (verificare_obligatorie), `b` (atribuire_nesigura), `c1` (clasificarea unui fișier de
scrieri_in_afara), `c2` (decizia din nod(): respins / raportat / ignorat).
Timpii din `c1` sunt în milisecunde, ai `b` în secunde.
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
  let campuri :=
    [("id", js s!"n{id}")] ++ tipJ ++
    (match iesiriJ with | some j => [("iesiri", j)] | none => []) ++
    (match verJ with | some j => [("verificare", j)] | none => []) ++
    (match motJ with | some j => [("fara_verificare", j)] | none => [])
  let j := "{" ++ ",".intercalate (campuri.map (fun (k, v) => js k ++ ":" ++ v)) ++ "}"
  pure (j, ⟨t, ies, ver, m⟩)

def caseA (activ : Bool) (noduri : List (String × NodV)) : String :=
  "{\"k\":\"a\",\"activ\":" ++ jb activ ++ ",\"noduri\":" ++ jl (noduri.map (·.1)) ++
    ",\"ok\":" ++ jb (acceptaGraf activ (noduri.map (·.2))) ++ "}"

def motive : List Motiv := [.lipsa, .text true, .text false, .altceva]

def genA : G (List String) := do
  let mut out : List String := []
  for _ in [0:2] do
    for activ in [true, false] do
      for t in tipuri do
        for ies in profile do
          for ver in [true, false] do
            for m in motive do
              out := out ++ [caseA activ [← genNod 0 t ies ver m]]
  for _ in [0:500] do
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
  let st := match stareNume n.status with | some s => [("status", js s)] | none => []
  let fin := match n.final with | some f => [("final", toString f)] | none => []
  let c := [("id", js s!"n{n.id}"), ("deps", jl (n.deps.map (fun d => js s!"n{d}")))] ++ st ++ fin ++
    [("izolat", jb n.izolat), ("copie", jb n.copie)]
  "{" ++ ",".intercalate (c.map (fun (k, v) => js k ++ ":" ++ v)) ++ "}"

def genB : G String := do
  let n := 2 + (← rnd 5)
  let mut ns : Array NodS := #[]
  for i in [0:n] do
    ns := ns.push (← genNodS i)
  let nid ← rnd n
  let start ← if (← chance 5) then pure none else pure (some (5 + (← rnd 8)))
  let res := nesigur ns.toList nid (start.getD 0)
  pure ("{\"k\":\"b\",\"noduri\":" ++ jl (ns.toList.map nodJson) ++ ",\"nid\":" ++ js s!"n{nid}" ++
    ",\"start\":" ++ jo start ++ ",\"nesigur\":" ++ (match res with | none => "null" | some j => js s!"n{j}") ++ "}")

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
  let f : Fis := ⟨mt, filtru != "nu", inIesiri, ignorat⟩
  let (cl, nou) := clasifica areIesiri start pana areIgnora f
  pure ("{\"k\":\"c1\",\"areIesiri\":" ++ jb areIesiri ++ ",\"start\":" ++ toString start ++
    ",\"pana\":" ++ jo pana ++ ",\"areIgnora\":" ++ jb areIgnora ++ ",\"mt\":" ++ toString mt ++
    ",\"filtru\":" ++ js filtru ++ ",\"inIesiri\":" ++ jb inIesiri ++ ",\"ignorat\":" ++ jo ignorat ++
    ",\"clasa\":" ++ js (claseNume cl) ++ ",\"ignora_nou\":" ++ jo nou ++ "}")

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
  let fj := fis.map (fun g => "[" ++ jb g.urmarit ++ "," ++ jb g.curat ++ "]")
  let bj := nodJson b
  pure ("{\"k\":\"c2\",\"strict\":" ++ jb strict ++ ",\"copie\":" ++ jb copie ++ ",\"gitOk\":" ++ jb gitOk ++
    ",\"startA\":" ++ toString startA ++ ",\"b\":" ++ bj ++ ",\"afara\":" ++ jl fj ++ ",\"verdict\":" ++ js v ++ "}")

def genToate : G (List String) := do
  let a ← genA
  let mut b : List String := []
  for _ in [0:1500] do b := b ++ [← genB]
  let mut c1 : List String := []
  for _ in [0:1500] do c1 := c1 ++ [← genC1]
  let mut c2 : List String := []
  for _ in [0:600] do c2 := c2 ++ [← genC2]
  pure (a ++ b ++ c1 ++ c2)

def main : IO Unit := do
  let (cazuri, _) := (genToate.run ⟨0x5EED_6AAF⟩)
  IO.println "["
  IO.println (",\n".intercalate cazuri)
  IO.println "]"
