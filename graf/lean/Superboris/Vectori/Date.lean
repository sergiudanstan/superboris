import Superboris.DatePersonale

/-
  `lake exe vectori_date`: scrie pe stdout, determinist, vectorii de test ai gărzii de date personale, cu verdictul
  MODELULUI Lean (`cnpValid`, `ibanValid`, `ibanDetect` din `Superboris.DatePersonale`) pentru fiecare caz.
  Ieșirea e comisă în `graf/lean/vectori/date.json` și o citește `graf/tests/test_lean_date.py`.

  Formatul JSON (versiune 1):
    {"versiune": 1,
     "cnp":  [{"id": n, "tag": "...", "input": "...", "valid": bool}, ...],
     "iban": [{"id": n, "tag": "...", "input": "...", "valid": bool|null, "detect": bool|null}, ...]}
  - `cnp.valid`: verdictul lui `cnpValid` pe șirul întreg. Testul cere ca `date_personale(input)` să conțină un CNP
    exact când `valid`, iar pe șirurile de 13 cifre cu prima cifră 1-9 și ca `cnp_valid(input) == valid`.
  - `iban.valid`: verdictul lui `ibanValid` (= `iban_valid` pe șirul fără spații); `null` dacă șirul nu e doar
    alfanumeric ASCII (Python ar ridica ValueError, nu se testează).
  - `iban.detect`: verdictul lui `ibanDetect` pe șirul întreg (`date_personale` găsește un IBAN); `null` dacă șirul
    nu e o potrivire întreagă a regexului și nu e scris integral cu litere mici (modelul nu spune nimic acolo).
-/
open Superboris.DatePersonale

def mix (x : UInt64) : UInt64 :=
  let z := x + 0x9E3779B97F4A7C15
  let z := (z ^^^ (z >>> 30)) * 0xBF58476D1CE4E5B9
  let z := (z ^^^ (z >>> 27)) * 0x94D049BB133111EB
  z ^^^ (z >>> 31)

/-- număr pseudo-aleator în `[0, m)`, determinist după `(sămânță, index)` -/
def rnd (seed i m : Nat) : Nat := (mix (UInt64.ofNat (seed * 1000003 + i))).toNat % m

def cifreStr (l : List Nat) : String := String.ofList (l.map fun d => Char.ofNat (48 + d))

/-- CNP cu cifra de control corectă -/
def mkCnp (s yy mm dd j nnn : Nat) : List Nat :=
  let p := [s, yy / 10, yy % 10, mm / 10, mm % 10, dd / 10, dd % 10, j / 10, j % 10, nnn / 100, nnn / 10 % 10, nnn % 10]
  p ++ [cifraControl (restControl p)]

def ziMax (s yy mm : Nat) : Nat := ((secole s).map fun sec => zileLuna (sec + yy) mm).foldl max 0

def judetN (k : Nat) : Nat := judete.getD (k % judete.length) 1

def jstr (s : String) : String := "\"" ++ s ++ "\""
def jb (b : Bool) : String := if b then "true" else "false"
def jbo (b : Option Bool) : String := match b with | some x => jb x | none => "null"

structure CazCnp where
  tag : String
  input : String

structure CazIban where
  tag : String
  input : String

def cnpCazuri : List CazCnp := Id.run do
  let mut r : Array CazCnp := #[]
  -- 1. valide aleatoare (toate condițiile îndeplinite)
  for i in List.range 300 do
    let s := 1 + rnd 1 i 9
    let yy := rnd 2 i 100
    let mm := 1 + rnd 3 i 12
    let dd := 1 + rnd 4 i (ziMax s yy mm)
    r := r.push ⟨"valid", cifreStr (mkCnp s yy mm dd (judetN (rnd 5 i 50)) (rnd 6 i 1000))⟩
  -- 2. cifra de control: toate cele 10 valori, pe 80 de baze
  for i in List.range 80 do
    let s := 1 + rnd 11 i 6
    let yy := rnd 12 i 100
    let mm := 1 + rnd 13 i 12
    let dd := 1 + rnd 14 i (ziMax s yy mm)
    let b := mkCnp s yy mm dd (judetN (rnd 15 i 50)) (rnd 16 i 1000)
    for c in List.range 10 do
      r := r.push ⟨"control", cifreStr (b.take 12 ++ [c])⟩
  -- 3. fiecare rest posibil 0..10 (r = 10 și r = 1 dau amândouă cifra 1), cu toate cele 10 cifre finale
  for rest in List.range 11 do
    let nnn := ((List.range 1000).find? fun n => restControl (mkCnp 1 80 5 15 12 n |>.take 12) == rest).getD 0
    let b := mkCnp 1 80 5 15 12 nnn
    for c in List.range 10 do
      r := r.push ⟨s!"control_r{rest}", cifreStr (b.take 12 ++ [c])⟩
  -- 4. luna: valorile de la margine și invalide, cu cifră de control corectă
  for s in [1, 5, 7] do
    for mm in [0, 1, 12, 13, 14, 19, 20, 99] do
      r := r.push ⟨s!"luna_{mm}", cifreStr (mkCnp s 85 mm 10 12 345)⟩
  -- 5. ziua: 29 februarie la fiecare (prima cifră, an de două cifre): ani bisecți și nebisecți, secole 1800/1900/2000
  for s in List.range' 1 9 do
    for yy in List.range 100 do
      r := r.push ⟨"feb29", cifreStr (mkCnp s yy 2 29 12 345)⟩
  -- 5b. marginile zilelor în fiecare lună, pentru un an obișnuit și unul bisect, pe două prime cifre
  for s in [1, 7] do
    for yy in [85, 84] do
      for mm in List.range' 1 12 do
        let d := zileLuna (1900 + yy) mm
        for dd in [0, 1, d - 1, d, d + 1, 31, 32] do
          r := r.push ⟨s!"zi_luna{mm}", cifreStr (mkCnp s yy mm dd 12 345)⟩
  -- 6. județul: fiecare cod 00..99
  for j in List.range 100 do
    r := r.push ⟨s!"judet_{j}", cifreStr (mkCnp 1 85 6 15 j 345)⟩
  -- 7. prima cifră 0, cu control calculat
  for i in List.range 9 do
    r := r.push ⟨"prima_0", cifreStr (mkCnp 0 (rnd 21 i 100) 6 15 12 (rnd 22 i 1000))⟩
  -- 8. formă: lungime, caractere
  let v := mkCnp 1 85 6 15 12 345
  r := r.push ⟨"forma_12", cifreStr (v.take 12)⟩
  r := r.push ⟨"forma_14", cifreStr (v ++ [3])⟩
  r := r.push ⟨"forma_goala", ""⟩
  r := r.push ⟨"forma_15", cifreStr (v ++ [3, 4])⟩
  for k in List.range 13 do
    r := r.push ⟨s!"forma_litera_{k}", String.ofList ((cifreStr v).toList.set k 'x')⟩
    if k ≥ 1 && k ≤ 12 then
      r := r.push ⟨s!"forma_spatiu_{k}", String.ofList ((cifreStr v).toList.set k ' ')⟩
  -- 9. substituție de o cifră în primele 12, cu cifra de control păstrată
  for i in List.range 100 do
    let s := 1 + rnd 31 i 6
    let yy := rnd 32 i 100
    let mm := 1 + rnd 33 i 12
    let dd := 1 + rnd 34 i (ziMax s yy mm)
    let b := mkCnp s yy mm dd (judetN (rnd 35 i 50)) (rnd 36 i 1000)
    for p in List.range 12 do
      let x := b.getD p 0
      let y := (x + 1 + rnd 37 (i * 12 + p) 9) % 10
      r := r.push ⟨"subst", cifreStr (b.set p y)⟩
  -- 9b. substituții care păstrează cifra de control (coliziunea 1 ↔ 10): toate pozițiile și valorile
  for n in List.range 1000 do
    let b := mkCnp 1 80 5 15 12 n
    for p in List.range 12 do
      for y in List.range 10 do
        let x := b.getD p 0
        if x != y then
          let b' := b.set p y
          if cifraControl (restControl b') == b.getD 12 0 then
            r := r.push ⟨"subst_coliziune", cifreStr b'⟩
  return r.toList

/-- Pașii: tare + 18..32 caractere de BBAN `(lungime, doar_cifre)` -/
def tari : List (String × Nat × Bool) :=
  [("RO", 20, false), ("DE", 18, true), ("GB", 18, false), ("FR", 23, false), ("IT", 23, false), ("ES", 20, true),
   ("NL", 14, false), ("BE", 12, true), ("AT", 16, true), ("PL", 24, true), ("CH", 17, false), ("SE", 20, true),
   ("NO", 11, true), ("MT", 27, false), ("BG", 18, false), ("HU", 24, true), ("GR", 23, false), ("PT", 21, true),
   ("CZ", 20, true), ("LU", 16, false), ("MD", 20, false), ("RS", 18, true), ("TR", 22, false), ("ZZ", 30, false)]

def alfabet : String := "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def bban (seed len cifre : Nat) (doarCifre : Bool) : List Char :=
  (List.range len).map fun i =>
    if doarCifre || (cifre + i) % 3 == 0 then Char.ofNat (48 + rnd seed (i * 7 + cifre) 10)
    else alfabet.toList.getD (10 + rnd seed (i * 7 + cifre) 26) 'A'

/-- IBAN cu cifrele de control corecte (mod-97), compact -/
def mkIban (cc : String) (b : List Char) : List Char :=
  let v := num ((b ++ cc.toList ++ ['0', '0']).flatMap cifreCar) % 97
  let k := 98 - v
  cc.toList ++ [Char.ofNat (48 + k / 10), Char.ofNat (48 + k % 10)] ++ b

def grupat (c : List Char) : List Char :=
  (c.toArray.toList.zipIdx.flatMap fun (ch, i) => if i > 0 && i % 4 == 0 then [' ', ch] else [ch])

def alnumAscii (s : String) : Bool := s.toList.all alnum

def mkCazIban (tag : String) (s : String) : Option CazIban :=
  some ⟨tag, s⟩

def ibanBaze : List (List Char) := Id.run do
  let mut r : Array (List Char) := #[]
  for t in tari do
    let (cc, len, dc) := t
    for k in List.range 4 do
      r := r.push (mkIban cc (bban (41 + k) len (k + 1) dc))
  return r.toList

def ibanCazuri : List CazIban := Id.run do
  let mut r : Array CazIban := #[]
  let baze := ibanBaze
  for (c, i) in baze.zipIdx do
    let s := String.ofList c
    r := r.push ⟨"valid_compact", s⟩
    r := r.push ⟨"valid_grupat", String.ofList (grupat c)⟩
    r := r.push ⟨"minuscule", s.toLower⟩
    r := r.push ⟨"minuscule_grupat", (String.ofList (grupat c)).toLower⟩
    r := r.push ⟨"coada_cuvant", String.ofList (grupat c) ++ " ABCD"⟩
    r := r.push ⟨"coada_cuvant_scurt", String.ofList (grupat c) ++ " AB"⟩
    -- spațiu pus în alt loc decât din 4 în 4
    for k in [1, 3, 4, 5, 8, 11] do
      if k < c.length then
        r := r.push ⟨s!"spatiu_{k}", String.ofList (c.take k ++ [' '] ++ c.drop k)⟩
    -- greșeli de un caracter, pe primele 40 de IBAN-uri
    if i < 40 then
      for p in List.range c.length do
        let x := c.getD p 'A'
        if x.isDigit then
          let y := Char.ofNat (48 + ((x.toNat - 48) + 1 + rnd 51 (i * 40 + p) 9) % 10)
          r := r.push ⟨"subst_cifra", String.ofList (c.set p y)⟩
        else
          let y := Char.ofNat (65 + ((x.toNat - 65) + 1 + rnd 52 (i * 40 + p) 25) % 26)
          r := r.push ⟨"subst_litera", String.ofList (c.set p y)⟩
        if p + 1 < c.length then
          let x2 := c.getD (p + 1) 'A'
          if x != x2 then
            let c' := (c.set p x2).set (p + 1) x
            let both := x.isDigit && x2.isDigit
            r := r.push ⟨if both then "transp_cifre" else "transp_mixt", String.ofList c'⟩
  -- lungimi la margine (compacte, cu cifre de control corecte)
  for len in [8, 9, 10, 11, 12, 13, 28, 29, 30, 31, 32] do
    for k in List.range 3 do
      r := r.push ⟨s!"lungime_{len + 4}", String.ofList (mkIban "ZZ" (bban (61 + k) len (k + 1) false))⟩
  -- șiruri alfanumerice aleatoare, nevalide aproape sigur
  for i in List.range 150 do
    let len := 12 + rnd 71 i 24
    r := r.push ⟨"aleator", String.ofList (((List.range len).map fun j => alfabet.toList.getD (rnd 72 (i * 40 + j) 36) 'A'))⟩
  return r.toList

def main : IO Unit := do
  let cnp := cnpCazuri
  let iban := ibanCazuri
  -- bazele trebuie să fie valide în modelul însuși
  for c in ibanBaze do
    unless ibanValidL c do
      IO.eprintln s!"IBAN de bază nevalid în model: {String.ofList c}"
      IO.Process.exit 1
  let cnpJ := cnp.zipIdx.map fun (c, i) =>
    s!"    \{\"id\": {i}, \"tag\": {jstr c.tag}, \"input\": {jstr c.input}, \"valid\": {jb (cnpValid c.input)}}"
  let ibanJ := iban.zipIdx.map fun (c, i) =>
    let valid : Option Bool := if alnumAscii c.input then some (ibanValid c.input) else none
    let lower := c.input.toList.all fun ch => !ch.isUpper
    let detect : Option Bool :=
      if ibanForma c.input.toList then some (ibanDetect c.input)
      else if lower && (c.input.toList.any Char.isLower) then some false else none
    s!"    \{\"id\": {i}, \"tag\": {jstr c.tag}, \"input\": {jstr c.input}, \"valid\": {jbo valid}, \"detect\": {jbo detect}}"
  IO.println "{"
  IO.println "  \"versiune\": 1,"
  IO.println ("  \"cnp\": [\n" ++ ",\n".intercalate cnpJ ++ "\n  ],")
  IO.println ("  \"iban\": [\n" ++ ",\n".intercalate ibanJ ++ "\n  ]")
  IO.println "}"
