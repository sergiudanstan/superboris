import Superboris.DatePersonale

/-
  `lake exe vectori_date`: scrie pe stdout, determinist, vectorii de test ai gărzii de date personale, cu verdictul
  MODELULUI Lean (`cnpValid`, `ibanValid`, `ibanDetect` din `Superboris.DatePersonale`) pentru fiecare caz.
  Ieșirea e comisă în `graf/lean/vectori/date.json` și o citește `graf/tests/test_lean_date.py`.

  Formatul JSON (versiune 3, compact: tablouri în loc de obiecte, o linie pe caz, fără cazuri cu același șir):
    {"versiune": 3,
     "registru": {"AD": 24, ...},                           // registrul IBAN din model, identic cu `graf.DP_IBAN_LUNGIMI`
     "etichete": ["valid", "control", ...],                 // tabela de etichete; cazurile o indexează
     "cnp":  [[eticheta, "șir", valid], ...],               // valid: 1 sau 0
     "iban": [[eticheta, "șir", valid, detect], ...],       // valid, detect: 1, 0 sau -1 (necunoscut)
     "hash_etichete": ["plin", "31", ...],                  // etichetele secțiunii `hash` (separate de `etichete`)
     "hash": [[eticheta, "intrare", "ieșire"], ...]}        // ieșire = `faraHashuri` pe intrare (ASCII, fără `"` și `\`)
  - cnp.valid: verdictul lui `cnpValid` pe șirul întreg. Testul cere ca `date_personale(șir)` să conțină un CNP exact
    când valid=1, iar pe șirurile de 13 cifre cu prima cifră 1-9 și ca `cnp_valid(șir) == valid`.
  - iban.valid: verdictul lui `ibanValid` (= `iban_valid` pe șir); -1 dacă șirul nu e doar alfanumeric ASCII
    (Python ar ridica ValueError, nu se testează).
  - hash: intrarea și ieșirea modelului `faraHashuri` (`audit.fara_hashuri`); testul cere `fara_hashuri(intrare) == ieșire`.
  - iban.detect: verdictul lui `ibanDetect` (`date_personale` găsește un IBAN în șirul întreg); -1 dacă șirul nu e o
    potrivire întreagă a regexului (modelul nu spune nimic acolo).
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

/-- un caz: etichetă și șir -/
structure Caz where
  tag : String
  input : String

def cnpCazuri : List Caz := Id.run do
  let mut r : Array Caz := #[]
  -- 1. valide aleatoare (toate condițiile îndeplinite)
  for i in List.range 150 do
    let s := 1 + rnd 1 i 9
    let yy := rnd 2 i 100
    let mm := 1 + rnd 3 i 12
    let dd := 1 + rnd 4 i (ziMax s yy mm)
    r := r.push ⟨"valid", cifreStr (mkCnp s yy mm dd (judetN (rnd 5 i 50)) (rnd 6 i 1000))⟩
  -- 2. cifra de control: toate cele 10 valori, pe 12 baze
  for i in List.range 12 do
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
      r := r.push ⟨"control_r", cifreStr (b.take 12 ++ [c])⟩
  -- 4. luna: valorile de la margine și invalide, cu cifră de control corectă
  for s in [1, 5, 7] do
    for mm in [0, 1, 12, 13, 14, 19, 20, 99] do
      r := r.push ⟨"luna", cifreStr (mkCnp s 85 mm 10 12 345)⟩
  -- 5. 29 februarie: fiecare prima cifră, ani bisecți și nebisecți, anii de secol 00 din 1800/1900/2000
  for s in List.range' 1 9 do
    for yy in [0, 1, 3, 4, 8, 12, 16, 50, 52, 96, 99] do
      r := r.push ⟨"feb29", cifreStr (mkCnp s yy 2 29 12 345)⟩
  -- 5b. marginile zilelor în fiecare lună: an obișnuit/bisect, prima cifră 1 și 7 (secol necunoscut)
  for (s, yy) in [(1, 85), (1, 84), (7, 85)] do
    for mm in List.range' 1 12 do
      let d := zileLuna (1900 + yy) mm
      for dd in [0, d, d + 1, 32] do
        r := r.push ⟨"zi_margine", cifreStr (mkCnp s yy mm dd 12 345)⟩
  -- 6. județul: fiecare cod 00..99 (marginile 00, 01, 48, 49, 50, 51, 52, 53 incluse)
  for j in List.range 100 do
    r := r.push ⟨"judet", cifreStr (mkCnp 1 85 6 15 j 345)⟩
  -- 7. prima cifră 0, cu control calculat
  for i in List.range 9 do
    r := r.push ⟨"prima_0", cifreStr (mkCnp 0 (rnd 21 i 100) 6 15 12 (rnd 22 i 1000))⟩
  -- 8. formă: lungime, caractere
  let v := mkCnp 1 85 6 15 12 345
  r := r.push ⟨"forma", cifreStr (v.take 12)⟩
  r := r.push ⟨"forma", cifreStr (v ++ [3])⟩
  r := r.push ⟨"forma", ""⟩
  r := r.push ⟨"forma", cifreStr (v ++ [3, 4])⟩
  for k in List.range 13 do
    r := r.push ⟨"forma_litera", String.ofList ((cifreStr v).toList.set k 'x')⟩
    if k ≥ 1 && k ≤ 12 then
      r := r.push ⟨"forma_spatiu", String.ofList ((cifreStr v).toList.set k ' ')⟩
  -- 9. substituție de o cifră în primele 12, cu cifra de control păstrată
  for i in List.range 25 do
    let s := 1 + rnd 31 i 6
    let yy := rnd 32 i 100
    let mm := 1 + rnd 33 i 12
    let dd := 1 + rnd 34 i (ziMax s yy mm)
    let b := mkCnp s yy mm dd (judetN (rnd 35 i 50)) (rnd 36 i 1000)
    for p in List.range 12 do
      let x := b.getD p 0
      let y := (x + 1 + rnd 37 (i * 12 + p) 9) % 10
      r := r.push ⟨"subst", cifreStr (b.set p y)⟩
  -- 9b. substituții care păstrează cifra de control (coliziunea 1 ↔ 10), primele 120
  let mut col := 0
  for n in List.range 1000 do
    let b := mkCnp 1 80 5 15 12 n
    for p in List.range 12 do
      for y in List.range 10 do
        let x := b.getD p 0
        if x != y && col < 120 then
          let b' := b.set p y
          if cifraControl (restControl b') == b.getD 12 0 then
            col := col + 1
            r := r.push ⟨"subst_coliziune", cifreStr b'⟩
  -- 10. CNP cu separatori: fiecare grupare uzuală cu fiecare separator, pe 8 CNP-uri valide
  for i in List.range 8 do
    let s := 1 + rnd 41 i 9
    let yy := rnd 42 i 100
    let mm := 1 + rnd 43 i 12
    let dd := 1 + rnd 44 i (ziMax s yy mm)
    let d := (cifreStr (mkCnp s yy mm dd (judetN (rnd 45 i 50)) (rnd 46 i 1000))).toList
    for g in grupari do
      for sep in separatori do
        r := r.push ⟨"grupat", String.ofList (grupeaza g sep d)⟩
  -- 10b. forme grupate care NU trebuie prinse: control greșit, lună 13, ziua 32, județ 99, separatori diferiți,
  -- grupări neuzuale, separatori neprevăzuți
  let ok := (cifreStr (mkCnp 1 80 1 1 22 114)).toList
  let sepSp := [' ']
  let g1 := [1, 6, 6]
  let ctl := (ok.getD 12 '0').toNat - 48
  r := r.push ⟨"grupat_control", String.ofList (grupeaza g1 sepSp (ok.take 12 ++ [Char.ofNat (48 + (ctl + 1) % 10)]))⟩
  r := r.push ⟨"grupat_control", String.ofList (grupeaza g1 ['-'] (ok.take 12 ++ [Char.ofNat (48 + (ctl + 5) % 10)]))⟩
  for (nume, l) in [("grupat_luna", mkCnp 1 80 13 1 22 114), ("grupat_zi", mkCnp 1 80 1 32 22 114),
      ("grupat_judet", mkCnp 1 80 1 1 99 114), ("grupat_zi", mkCnp 1 85 2 29 22 114)] do
    for sep in [[' '], ['-']] do
      r := r.push ⟨nume, String.ofList (grupeaza g1 sep (cifreStr l).toList)⟩
  let a := ok.take 1
  let b6 := (ok.drop 1).take 6
  let c6 := ok.drop 7
  r := r.push ⟨"grupat_separatori_diferiti", String.ofList (a ++ [' '] ++ b6 ++ ['-'] ++ c6)⟩
  r := r.push ⟨"grupat_separatori_diferiti", String.ofList (a ++ ['-'] ++ b6 ++ [' '] ++ c6)⟩
  r := r.push ⟨"grupat_separatori_diferiti", String.ofList (a ++ ['-', ' '] ++ b6 ++ [' ', '-'] ++ c6)⟩
  r := r.push ⟨"grupat_dublu_spatiu", String.ofList (a ++ [' ', ' '] ++ b6 ++ [' ', ' '] ++ c6)⟩
  r := r.push ⟨"grupat_neuzual", String.ofList (grupeaza [2, 5, 6] sepSp ok)⟩
  r := r.push ⟨"grupat_neuzual", String.ofList (grupeaza [3, 3, 7] ['-'] ok)⟩
  r := r.push ⟨"grupat_neuzual", String.ofList (grupeaza [1, 6, 3, 3] sepSp ok)⟩
  r := r.push ⟨"grupat_neuzual", String.ofList (grupeaza [1, 2, 2, 2, 6] sepSp ok)⟩
  r := r.push ⟨"grupat_sep_neprevazut", String.ofList (grupeaza g1 ['_'] ok)⟩
  r := r.push ⟨"grupat_sep_neprevazut", String.ofList (grupeaza g1 ['.'] ok)⟩
  r := r.push ⟨"grupat_sep_neprevazut", String.ofList (grupeaza g1 ['/'] ok)⟩
  return r.toList

/-- Țara, lungimea BBAN-ului, doar cifre? -/
def tari : List (String × Nat × Bool) :=
  [("RO", 20, false), ("DE", 18, true), ("GB", 18, false), ("FR", 23, false), ("IT", 23, false), ("ES", 20, true),
   ("NL", 14, false), ("BE", 12, true), ("AT", 16, true), ("PL", 24, true), ("CH", 17, false), ("SE", 20, true),
   ("NO", 11, true), ("MT", 27, false), ("BG", 18, false), ("HU", 24, true), ("GR", 23, false), ("PT", 21, true),
   ("CZ", 20, true), ("LU", 16, false), ("MD", 20, false), ("RS", 18, true), ("TR", 22, false), ("RU", 29, false)]

def alfabet : String := "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def bban (seed len cifre : Nat) (doarCifre : Bool) : List Char :=
  (List.range len).map fun i =>
    if doarCifre || (cifre + i) % 3 == 0 then Char.ofNat (48 + rnd seed (i * 7 + cifre) 10)
    else alfabet.toList.getD (10 + rnd seed (i * 7 + cifre) 26) 'A'

def cd2 (k : Nat) : List Char := [Char.ofNat (48 + k / 10), Char.ofNat (48 + k % 10)]

/-- IBAN cu cifrele de control corecte (mod-97), compact -/
def mkIban (cc : String) (b : List Char) : List Char :=
  cc.toList ++ cd2 (98 - num ((b ++ cc.toList ++ ['0', '0']).flatMap cifreCar) % 97) ++ b

def grupat (c : List Char) : List Char :=
  c.zipIdx.flatMap fun (ch, i) => if i > 0 && i % 4 == 0 then [' ', ch] else [ch]

def alnumAscii (s : String) : Bool := s.toList.all alnum

def ibanBaze : List (List Char) := Id.run do
  let mut r : Array (List Char) := #[]
  for t in tari do
    let (cc, len, dc) := t
    for k in List.range 2 do
      r := r.push (mkIban cc (bban (41 + k) len (k + 1) dc))
  return r.toList

def minuscule (c : List Char) : List Char := c.map Char.toLower
def mixtTara (c : List Char) : List Char := c.take 2 |>.map Char.toLower |> (· ++ c.drop 2)
def mixtAlt (c : List Char) : List Char := c.zipIdx.map fun (ch, i) => if i % 2 == 1 then ch.toLower else ch

def ibanCazuri : List Caz := Id.run do
  let mut r : Array Caz := #[]
  let baze := ibanBaze
  for (c, i) in baze.zipIdx do
    let g := grupat c
    r := r.push ⟨"valid_compact", String.ofList c⟩
    r := r.push ⟨"valid_grupat", String.ofList g⟩
    r := r.push ⟨"minuscule", String.ofList (minuscule c)⟩
    r := r.push ⟨"minuscule_grupat", String.ofList (minuscule g)⟩
    r := r.push ⟨"mixt_tara", String.ofList (mixtTara c)⟩
    r := r.push ⟨"mixt_alternat", String.ofList (mixtAlt c)⟩
    r := r.push ⟨"mixt_alternat_grupat", String.ofList (mixtAlt g)⟩
    -- separatori `-` și spațiu după codul de țară (`RO49-AAAA-…`, `RO 49 AAAA …`)
    let cc := c.take 2
    let cd := (c.drop 2).take 2
    let gr (sep : Char) := (c.drop 4).zipIdx.flatMap fun (ch, j) => if j > 0 && j % 4 == 0 then [sep, ch] else [ch]
    r := r.push ⟨"cratime", String.ofList (cc ++ cd ++ ['-'] ++ gr '-')⟩
    r := r.push ⟨"cratime_tara", String.ofList (cc ++ ['-'] ++ cd ++ ['-'] ++ gr '-')⟩
    r := r.push ⟨"spatiu_dupa_tara", String.ofList (cc ++ [' '] ++ cd ++ [' '] ++ gr ' ')⟩
    r := r.push ⟨"separatori_amestecati", String.ofList (cc ++ [' '] ++ cd ++ ['-'] ++ gr '-')⟩
    r := r.push ⟨"cratime_minuscule", String.ofList (minuscule (cc ++ cd ++ ['-'] ++ gr '-'))⟩
    r := r.push ⟨"coada_cuvant", String.ofList g ++ " ABCD"⟩
    r := r.push ⟨"coada_cuvant", String.ofList (minuscule g) ++ " abcd"⟩
    r := r.push ⟨"coada_cuvant_scurt", String.ofList g ++ " AB"⟩
    -- spațiu pus în alt loc decât din 4 în 4
    for k in [1, 3, 5, 8] do
      if k < c.length then
        r := r.push ⟨"spatiu", String.ofList (c.take k ++ [' '] ++ c.drop k)⟩
    -- frontiera c[3]/c[4] a rearanjării: substituție pe c[3] și transpoziția (3, 4), pe toate bazele
    let x3 := c.getD 3 '0'
    let x4 := c.getD 4 '0'
    r := r.push ⟨"subst_frontiera", String.ofList (c.set 3 (Char.ofNat (48 + ((x3.toNat - 48) + 1 + rnd 53 i 9) % 10)))⟩
    if x3 != x4 then
      r := r.push ⟨"transp_frontiera", String.ofList ((c.set 3 x4).set 4 x3)⟩
    -- greșeli de un caracter, pe toate pozițiile, la 12 baze (câte una din jumătate de țară)
    if i % 4 == 0 then
      for p in List.range c.length do
        let x := c.getD p 'A'
        if x.isDigit then
          let y := Char.ofNat (48 + ((x.toNat - 48) + 1 + rnd 51 (i * 40 + p) 9) % 10)
          r := r.push ⟨"subst_cifra", String.ofList (c.set p y)⟩
          if p % 7 == 0 then
            r := r.push ⟨"subst_cifra_minuscule", String.ofList (minuscule (c.set p y))⟩
        else
          let y := Char.ofNat (65 + ((x.toNat - 65) + 1 + rnd 52 (i * 40 + p) 25) % 26)
          r := r.push ⟨"subst_litera", String.ofList (c.set p y)⟩
        if p + 1 < c.length then
          let x2 := c.getD (p + 1) 'A'
          if x != x2 then
            let c' := (c.set p x2).set (p + 1) x
            r := r.push ⟨if x.isDigit && x2.isDigit then "transp_cifre" else "transp_mixt", String.ofList c'⟩
  -- cifre de control la marginile ISO 13616 (02-98): același BBAN cu restul 1 și 00/01/02/97/98/99
  for t in [("GB", 18), ("DE", 18), ("RO", 20)] do
    let (cc, len) := t
    for k in [0, 1, 2, 97, 98, 99] do
      let mut gasite := 0
      for seed in List.range 3000 do
        let b := bban (80 + seed) len 1 true
        let c := cc.toList ++ cd2 k ++ b
        if gasite < 2 && num (cifreIban c) % 97 == 1 then
          gasite := gasite + 1
          r := r.push ⟨"control_iso", String.ofList c⟩
          r := r.push ⟨"control_iso", String.ofList (grupat c)⟩
  -- registrul întreg: câte un IBAN valid pe țară, apoi aceeași țară cu BBAN-ul cu un caracter mai scurt/lung
  -- (mod-97 corect, dar lungimea nu e a țării)
  for (cc, n) in registru do
    let b := bban (91 + n) (n - 4) 3 false
    r := r.push ⟨"registru", String.ofList (mkIban cc b)⟩
    r := r.push ⟨"lungime_gresita", String.ofList (mkIban cc (b.take (n - 5)))⟩
    r := r.push ⟨"lungime_gresita", String.ofList (mkIban cc (b ++ ['7']))⟩
  -- lungimi greșite pe țări cunoscute (RO, DE, NO cea mai scurtă, RU cea mai lungă, MT), și cu litere mici
  for (cc, n) in [("RO", 24), ("DE", 22), ("NO", 15), ("RU", 33), ("MT", 31)] do
    for d in [1, 2, 4, 5] do
      let c := mkIban cc (bban (95 + d) (n - 4 + d - 3) 1 true)
      r := r.push ⟨"lungime_gresita", String.ofList c⟩
      r := r.push ⟨"lungime_gresita", String.ofList (minuscule c)⟩
  -- țări necunoscute, cu mod-97 și lungimea unei țări reale
  for cc in ["ZZ", "XX", "AA", "QQ", "US", "CN", "JP", "AB"] do
    for n in [20, 24] do
      r := r.push ⟨"tara_necunoscuta", String.ofList (mkIban cc (bban (97 + n) (n - 4) 2 true))⟩
  -- identificatori hexadecimali în litere mici, cu mod-97 corect și cifre de control 02-98
  for (cc, i) in ["aa", "ab", "ac", "af", "ca", "cb", "cc", "da", "db", "fa", "fb", "fc"].zipIdx do
    for n in [15, 17, 24] do
      let b := (List.range (n - 4)).map fun j => "0123456789abcdef".toList.getD (rnd (99 + i) (n * 40 + j) 16) '0'
      r := r.push ⟨"hex_mod97_valid", String.ofList (minuscule (mkIban cc b))⟩
  -- șiruri alfanumerice aleatoare, nevalide aproape sigur
  for i in List.range 80 do
    let len := 12 + rnd 71 i 24
    r := r.push ⟨"aleator", String.ofList (((List.range len).map fun j => alfabet.toList.getD (rnd 72 (i * 40 + j) 36) 'A'))⟩
  return r.toList

/-! ## `faraHashuri`: intrări cu rulaje hex și ieșirea modelului -/

/-- rulaj de `n` caractere hex (litere mici sau mari, după `maj`), determinist; prima cifră după `prima` (cifră sau literă) -/
def hexRun (seed n : Nat) (maj : Bool) (prima : Char) : List Char :=
  let alf := (if maj then "0123456789ABCDEF" else "0123456789abcdef").toList
  prima :: (List.range (n - 1)).map fun j => alf.getD (rnd seed (n * 64 + j) 16) '0'

def hashCazuri : List Caz := Id.run do
  let mut r : Array Caz := #[]
  let adauga (r : Array Caz) (t : String) (l : List Char) : Array Caz := r.push ⟨t, String.ofList l⟩
  let h32 := hexRun 201 32 false 'a'
  let h32c := hexRun 202 32 false '7'
  let h40 := hexRun 203 40 false 'e'
  let h64 := hexRun 204 64 false 'b'
  -- 1. rulaje singure, la lungimi în jurul pragului 32, litere mici și mari, început cu literă sau cu cifră
  for n in [1, 16, 30, 31, 32, 33, 34, 40, 64, 65, 128] do
    for maj in [false, true] do
      for prima in ['a', 'F', '7', '0'] do
        r := adauga r "singur" (hexRun (300 + n) n maj prima)
  -- 2. contexte: prefix x sufix, pe 31 / 32 / 64 de caractere (limită, minim, SHA-256)
  let prefixe : List String := ["", "0x", "0X", "id_", "h: ", "sha256:", "x", "g", "z", "_", "-", "/", ".", "7/", "7.", "7-",
    "a/", "07", "0xx", " 0x", "(", "[", "id-", "I_"]
  let sufixe : List String := ["", "x", "g", "_", " ", ".", "-", "z9", "/2026", "0", "a", ")", "G", "_x", ".txt"]
  for (n, i) in [31, 32, 64].zipIdx do
    for (p, j) in prefixe.zipIdx do
      for (sf, k) in sufixe.zipIdx do
        let maj := (rnd 205 (i * 1000 + j * 20 + k) 3) == 0
        let prima := ['a', '3', 'C', '0'].getD ((j + k) % 4) 'a'
        r := adauga r s!"ctx{n}" (p.toList ++ hexRun (206 + i) n maj prima ++ sf.toList)
  -- 3. telefon lipit de hex, telefon separat prin spațiu, număr cu an urmat de hex
  let tel := "0722123456".toList
  r := adauga r "tel_lipit" (tel ++ h32)
  r := adauga r "tel_lipit" (tel ++ h40)
  r := adauga r "tel_lipit" (tel ++ h32c)
  r := adauga r "tel_spatiu" (tel ++ ' ' :: h32)
  r := adauga r "tel_spatiu" (tel ++ ' ' :: h32c)
  r := adauga r "tel_spatiu" (h32 ++ ' ' :: tel)
  r := adauga r "tel_spatiu" (h40 ++ ", ".toList ++ tel ++ ".".toList)
  r := adauga r "tel_dupa_hash" (h32c ++ "/".toList ++ tel)
  r := adauga r "tel_anul" (tel ++ "/2026".toList ++ h32)
  r := adauga r "tel_anul" (tel ++ "/2026".toList ++ h32c)
  r := adauga r "tel_anul" (tel ++ "-2026".toList ++ h40)
  r := adauga r "tel_anul" (tel ++ ".2026".toList ++ h40)
  r := adauga r "tel_anul" (tel ++ "/2026".toList ++ " ".toList ++ h32)
  r := adauga r "tel_anul" (tel ++ "/2026".toList ++ hexRun 207 28 false 'c')
  r := adauga r "tel_anul" (tel ++ "/".toList ++ h32)
  r := adauga r "tel_anul" (tel ++ "-".toList ++ h32)
  r := adauga r "tel_anul" (tel ++ "/0x".toList ++ h32)
  r := adauga r "tel_anul" (tel ++ "/0x".toList ++ h32c)
  r := adauga r "tel_anul" ("+40 ".toList ++ tel ++ "/2026".toList ++ h40)
  r := adauga r "tel_anul" (tel ++ "_2026".toList ++ h40)
  r := adauga r "tel_anul" ("7/".toList ++ h32c)
  r := adauga r "tel_anul" ("7//".toList ++ h32c)
  r := adauga r "tel_anul" ("7/ ".toList ++ h32c)
  r := adauga r "tel_anul" ("77/".toList ++ h32c)
  r := adauga r "tel_anul" ("a7/".toList ++ h32c)
  r := adauga r "tel_anul" ("7a/".toList ++ h32c)
  r := adauga r "tel_anul" (".7/".toList ++ h32c)
  -- 4. început și sfârșit de șir, mai multe hash-uri, vecini litere g-z
  r := adauga r "capete" h32
  r := adauga r "capete" h64
  r := adauga r "capete" (h32 ++ " ".toList ++ h32)
  r := adauga r "capete" (h32 ++ h32)
  r := adauga r "capete" (h32 ++ "_".toList ++ h32c)
  r := adauga r "capete" (h32 ++ "-".toList ++ h40 ++ ".".toList ++ h64)
  r := adauga r "capete" ("0x".toList ++ h32 ++ " 0x".toList ++ h40)
  r := adauga r "capete" ("0x0x".toList ++ h32)
  r := adauga r "capete" ("0x".toList ++ hexRun 208 31 false 'a')
  r := adauga r "capete" ("0x".toList ++ hexRun 209 30 false 'a' ++ "x".toList)
  r := adauga r "capete" ("0x".toList)
  r := adauga r "capete" ("".toList)
  r := adauga r "capete" (" ".toList)
  for c in "ghijklmnopqrstuvwxyzGHIJKLMNOPQRSTUVWXYZ".toList do
    r := adauga r "litere_gz" (c :: h32)
    r := adauga r "litere_gz" (h32 ++ [c])
    r := adauga r "litere_gz" ('_' :: h32 ++ ['_', c])
  -- 5. șiruri aleatoare dintr-un alfabet cu mult hex (hash-uri parțiale, separatori, litere g-z, cifre)
  let alf := "0123456789abcdefABCDEF0123456789abcdef0123456789abcdef xX_-./gz,:;".toList
  for i in List.range 120 do
    let len := 20 + rnd 210 i 90
    r := adauga r "aleator" ((List.range len).map fun j => alf.getD (rnd 211 (i * 128 + j) alf.length) 'a')
  return r.toList

def hashSir (c : Caz) : String := String.ofList (faraHashuri c.input.toList)

/-- elimină cazurile cu același șir (păstrează primul) -/
def fara_duplicate (l : List Caz) : List Caz := Id.run do
  let mut vazute : Array String := #[]
  let mut r : Array Caz := #[]
  for c in l do
    unless vazute.contains c.input do
      vazute := vazute.push c.input
      r := r.push c
  return r.toList

def b3 (b : Option Bool) : String := match b with | some true => "1" | some false => "0" | none => "-1"

def main : IO Unit := do
  let cnp := fara_duplicate cnpCazuri
  let iban := fara_duplicate ibanCazuri
  let hash := fara_duplicate hashCazuri
  -- bazele trebuie să fie valide în model
  for c in ibanBaze do
    unless ibanValidL c do
      IO.eprintln s!"IBAN de bază nevalid în model: {String.ofList c}"
      IO.Process.exit 1
  let etichete := ((cnp ++ iban).map (·.tag)).foldl (fun a t => if a.contains t then a else a.push t) (#[] : Array String)
  let idx (t : String) : Nat := (etichete.findIdx? (· == t)).getD 0
  let hEtichete := hash.map (·.tag) |>.foldl (fun a t => if a.contains t then a else a.push t) (#[] : Array String)
  let hIdx (t : String) : Nat := (hEtichete.findIdx? (· == t)).getD 0
  let hashJ := hash.map fun c => s!"[{hIdx c.tag},\"{c.input}\",\"{hashSir c}\"]"
  let cnpJ := cnp.map fun c => s!"[{idx c.tag},\"{c.input}\",{b3 (some (cnpDetect c.input))}]"
  let ibanJ := iban.map fun c =>
    let valid : Option Bool := if alnumAscii c.input then some (ibanValid c.input) else none
    let detect : Option Bool := if ibanForma c.input.toList then some (ibanDetect c.input) else none
    s!"[{idx c.tag},\"{c.input}\",{b3 valid},{b3 detect}]"
  IO.println "{\"versiune\":3,"
  IO.println ("\"registru\":{" ++ ",".intercalate (registru.map fun p => s!"\"{p.1}\":{p.2}") ++ "},")
  IO.println ("\"etichete\":[" ++ ",".intercalate (etichete.toList.map fun t => s!"\"{t}\"") ++ "],")
  IO.println ("\"cnp\":[\n" ++ ",\n".intercalate cnpJ ++ "\n],")
  IO.println ("\"iban\":[\n" ++ ",\n".intercalate ibanJ ++ "\n],")
  IO.println ("\"hash_etichete\":[" ++ ",".intercalate (hEtichete.toList.map fun t => s!"\"{t}\"") ++ "],")
  IO.println ("\"hash\":[\n" ++ ",\n".intercalate hashJ ++ "\n]}")
