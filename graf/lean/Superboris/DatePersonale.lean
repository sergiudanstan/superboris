/-
  Garda de date personale din `graf/scripts/graf.py` (`cnp_valid`, `iban_valid`, `date_personale`): modelul formal al CNP-ului
  și al IBAN-ului, cu teoremele lor. Doar Lean core, fără Mathlib; nicio axiomă nouă și niciun `native_decide` (calculele finite folosesc `decide +kernel`).

  Ce acoperă: regulile de validare ale CNP-ului și mod-97 al IBAN-ului, ca funcții pe liste de cifre / caractere ASCII,
  și `audit.fara_hashuri` (hash-urile hex de cel puțin 32 de caractere, înlocuite cu spații), model `faraHashuri` pe
  intrare ASCII, cu teoremele că lungimea și pozițiile se păstrează și că fiecare caracter rămâne sau devine spațiu.
  Ce NU acoperă: telefonul și emailul (regexuri fără specificație formală), regexurile DP_CNP / DP_IBAN în general
  (sunt modelate doar ca formă a unui șir întreg, `ibanForma`) și cifrele Unicode (`\d` din Python le potrivește,
  modelul e pe ASCII; la fel `\d` și `\w` din `fara_hashuri`: modelul le ia ASCII). Nu demonstrează că `fara_hashuri`
  face pentru telefon sau CNP ce trebuie, doar că nu mută nimic și doar înlocuiește cu spații. Legătura dintre acest model și codul Python o dă DOAR testul diferențial
  `graf/tests/test_lean_date.py`, pe vectorii din `graf/lean/vectori/date.json`; nu e demonstrată.
-/
namespace Superboris
namespace DatePersonale

/-! ## Numere din liste de cifre -/

def pas (n d : Nat) : Nat := 10 * n + d

/-- Valoarea numerică a unei liste de cifre zecimale (cea mai semnificativă întâi): `int("".join(...))` din Python. -/
def num (l : List Nat) : Nat := l.foldl pas 0

theorem foldl_pas (l : List Nat) : ∀ n, l.foldl pas n = n * 10 ^ l.length + num l := by
  induction l with
  | nil => intro n; simp [num]
  | cons d t ih =>
    intro n
    rw [List.foldl_cons, ih, List.length_cons, Nat.pow_succ]
    have h : num (d :: t) = d * 10 ^ t.length + num t := by
      have := ih d
      show List.foldl pas (pas 0 d) t = _
      rw [show pas 0 d = d by simp [pas]]
      exact this
    rw [h]
    simp only [pas]
    grind

theorem num_append (a b : List Nat) : num (a ++ b) = num a * 10 ^ b.length + num b := by
  unfold num
  rw [List.foldl_append, foldl_pas]
  rfl

theorem num_nil : num [] = 0 := rfl

theorem num_singleton (d : Nat) : num [d] = d := by simp [num, pas]

/-- Algoritmul incremental, cifră cu cifră: `r ↦ (10 r + d) mod 97`. -/
def modInc (l : List Nat) : Nat := l.foldl (fun r d => (10 * r + d) % 97) 0

theorem foldl_mod_eq (l : List Nat) :
    ∀ r, l.foldl (fun r d => (10 * r + d) % 97) (r % 97) = (l.foldl pas r) % 97 := by
  induction l with
  | nil => intro r; simp
  | cons d t ih =>
    intro r
    rw [List.foldl_cons, List.foldl_cons, ← ih (pas r d)]
    simp only [pas]
    congr 1
    omega

/-- Algoritmul incremental este egal cu valoarea numerică mod 97, pentru orice listă de cifre
(cifrele nu trebuie nici măcar să fie < 10: identitatea e aritmetică). -/
theorem modInc_eq (l : List Nat) : modInc l = num l % 97 := by
  have := foldl_mod_eq l 0
  simpa [modInc, num] using this

/-! ## Fapte despre 97 și 10 (97 e prim, 10 e inversabil mod 97) -/

theorem mul10_ne : ∀ q < 97, q ≠ 0 → (10 * q) % 97 ≠ 0 := by decide

theorem pow10_ne (k : Nat) : 10 ^ k % 97 ≠ 0 := by
  induction k with
  | zero => decide
  | succ k ih =>
    rw [Nat.pow_succ, Nat.mul_comm, Nat.mul_mod]
    have := mul10_ne (10 ^ k % 97) (Nat.mod_lt _ (by decide)) ih
    simpa [Nat.mod_mod] using this

theorem mul_ne : ∀ u < 10, ∀ q < 97, u ≠ 0 → q ≠ 0 → (u * q) % 97 ≠ 0 := by decide

theorem mul9_ne : ∀ u < 10, ∀ q < 97, u ≠ 0 → q ≠ 0 → (9 * u * q) % 97 ≠ 0 := by decide

/-- 10 are ordinul 96 mod 97: `10^j ≢ 1` pentru 0 < j < 96. -/
theorem pow10_ne_one : ∀ j < 96, 0 < j → 10 ^ j % 97 ≠ 1 := by decide

/-- Dacă `e < 10` nenul și `p` nenul mod 97, atunci `e * p` și `9 * e * p` nu se împart la 97. -/
theorem prod_ne (e p : Nat) (he : e < 10) (he0 : e ≠ 0) (hp : p % 97 ≠ 0) : (e * p) % 97 ≠ 0 := by
  rw [Nat.mul_mod, Nat.mod_eq_of_lt (show e < 97 by omega)]
  exact mul_ne e he (p % 97) (Nat.mod_lt _ (by decide)) he0 hp

theorem prod9_ne (e p : Nat) (he : e < 10) (he0 : e ≠ 0) (hp : p % 97 ≠ 0) : (9 * e * p) % 97 ≠ 0 := by
  rw [Nat.mul_mod, show 9 * e % 97 = 9 * e by omega]
  have := mul9_ne e he (p % 97) (Nat.mod_lt _ (by decide)) he0 hp
  simpa [Nat.mul_assoc] using this

/-! ## IBAN: modelul lui `iban_valid` (graf.py) -/

/-- `int(x, 36)` din Python, pentru caractere ASCII alfanumerice (litera mică e acceptată la fel ca cea mare). -/
def valCar (c : Char) : Nat :=
  if c.isDigit then c.toNat - 48 else if c.isUpper then c.toNat - 55 else c.toNat - 87

def alnum (c : Char) : Bool := c.isDigit || c.isUpper || c.isLower

/-- `str(int(x, 36))`: o cifră pentru 0-9, două cifre pentru literele A-Z (10-35). -/
def cifreCar (c : Char) : List Nat :=
  let v := valCar c
  if v < 10 then [v] else [v / 10, v % 10]

/-- `c[4:] + c[:4]` -/
def rot (c : List Char) : List Char := c.drop 4 ++ c.take 4

/-- `"".join(str(int(x, 36)) for x in c[4:] + c[:4])`, ca listă de cifre -/
def cifreIban (c : List Char) : List Nat := (rot c).flatMap cifreCar

/-- Cifrele de control (pozițiile 3-4): `int(c[2:4])`. -/
def cdIban (c : List Char) : Nat := 10 * ((c.getD 2 ' ').toNat - 48) + ((c.getD 3 ' ').toNat - 48)

/-- Registrul IBAN (ISO 13616-2): cod de țară ↦ lungimea totală a IBAN-ului. Identic cu `DP_IBAN_LUNGIMI` din `graf.py`
(testul diferențial verifică egalitatea). Sursa: „IBAN Registry”, SWIFT, Release 99, decembrie 2024
(https://www.swift.com/resource/iban-registry-pdf); PDF-ul nu a putut fi descărcat (403 pentru clienți automați), tabelul
vine din Wikipedia „International Bank Account Number”, secțiunea „IBAN formats by country”, care citează acel release,
și e verificat contra `schwifty` 2026.11.4 (88 de coduri comune, aceleași lungimi). 89 de țări. -/
def registru : List (String × Nat) :=
  [("AD", 24), ("AE", 23), ("AL", 28), ("AT", 20), ("AZ", 28), ("BA", 20), ("BE", 16), ("BG", 22), ("BH", 22),
    ("BI", 27), ("BR", 29), ("BY", 28), ("CH", 21), ("CR", 22), ("CY", 28), ("CZ", 24), ("DE", 22), ("DJ", 27),
    ("DK", 18), ("DO", 28), ("EE", 20), ("EG", 29), ("ES", 24), ("FI", 18), ("FK", 18), ("FO", 18), ("FR", 27),
    ("GB", 22), ("GE", 22), ("GI", 23), ("GL", 18), ("GR", 27), ("GT", 28), ("HN", 28), ("HR", 21), ("HU", 28),
    ("IE", 22), ("IL", 23), ("IQ", 23), ("IS", 26), ("IT", 27), ("JO", 30), ("KW", 30), ("KZ", 20), ("LB", 28),
    ("LC", 32), ("LI", 21), ("LT", 20), ("LU", 20), ("LV", 21), ("LY", 25), ("MC", 27), ("MD", 24), ("ME", 22),
    ("MK", 19), ("MN", 20), ("MR", 27), ("MT", 31), ("MU", 30), ("NI", 28), ("NL", 18), ("NO", 15), ("OM", 23),
    ("PK", 24), ("PL", 28), ("PS", 29), ("PT", 25), ("QA", 29), ("RO", 24), ("RS", 22), ("RU", 33), ("SA", 24),
    ("SC", 31), ("SD", 18), ("SE", 24), ("SI", 19), ("SK", 24), ("SM", 27), ("SO", 23), ("ST", 25), ("SV", 28),
    ("TL", 23), ("TN", 24), ("TR", 26), ("UA", 29), ("VA", 22), ("VG", 24), ("XK", 20), ("YE", 30)]

/-- `DP_IBAN_LUNGIMI.get(cod)` -/
def lungimeReg (cod : List Char) : Option Nat := (registru.find? fun p => p.1.toList == cod).map (·.2)

/-- `c[:2].upper()` -/
def codTara (c : List Char) : List Char := (c.take 2).map Char.toUpper

theorem registru_89 : registru.length = 89 := by decide
theorem registru_coduri_unice : (registru.map Prod.fst).Nodup := by decide
theorem registru_lungimi_in_15_34 : ∀ p ∈ registru, 15 ≤ p.2 ∧ p.2 ≤ 34 := by decide
theorem registru_RO : lungimeReg ['R', 'O'] = some 24 := by decide
theorem registru_ZZ : lungimeReg ['Z', 'Z'] = none := by decide

theorem lungimeReg_15_34 (cod : List Char) (n : Nat) (h : lungimeReg cod = some n) : 15 ≤ n ∧ n ≤ 34 := by
  unfold lungimeReg at h
  cases hf : registru.find? (fun p => p.1.toList == cod) with
  | none => simp [hf] at h
  | some p =>
    have hm := List.mem_of_find?_eq_some hf
    simp only [hf, Option.map_some, Option.some.injEq] at h
    subst h
    exact registru_lungimi_in_15_34 p hm

/-- `iban_valid` (graf.py, după `c = c.upper()`): `DP_IBAN_LUNGIMI.get(c[:2]) == len(c)` (țară din registru, cu lungimea ei; implică 15 <= len <= 33), `c[2:4]` cifre cu `2 <= int(c[2:4]) <= 98`
(ISO 13616) și `int(n) % 97 == 1`. Python ar ridica ValueError pe caractere nealfanumerice; aici sunt respinse (nu se
ajunge la ele: `DP_IBAN` nu le potrivește). `valCar` primește litere mici ca mari, ca `int(x, 36)`. -/
def ibanValidL (c : List Char) : Bool :=
  (lungimeReg (codTara c) == some c.length) && c.all alnum
    && (c.getD 2 ' ').isDigit && (c.getD 3 ' ').isDigit && decide (2 ≤ cdIban c ∧ cdIban c ≤ 98)
    && num (cifreIban c) % 97 == 1

def ibanValid (s : String) : Bool := ibanValidL s.toList

/-- Cifrele de control sunt două cifre între 02 și 98. -/
def ControlIban (c : List Char) : Prop :=
  (c.getD 2 ' ').isDigit = true ∧ (c.getD 3 ' ').isDigit = true ∧ 2 ≤ cdIban c ∧ cdIban c ≤ 98

/-- Țara e în registru și lungimea e cea a țării. -/
def LungimeTara (c : List Char) : Prop := lungimeReg (codTara c) = some c.length

/-- Specificația: țară și lungime din registru, caractere, cifre de control, restul. -/
def IbanSpec (c : List Char) : Prop :=
  LungimeTara c ∧ (∀ x ∈ c, alnum x = true) ∧ ControlIban c ∧ num (cifreIban c) % 97 = 1

theorem ibanValid_iff (c : List Char) : ibanValidL c = true ↔ IbanSpec c := by
  simp [ibanValidL, IbanSpec, LungimeTara, ControlIban, List.all_eq_true, and_assoc]

/-- Variantă incrementală a aceleiași validări: dacă Python (sau oricine) calculează restul cifră cu cifră,
verdictul e același. -/
theorem ibanValid_incremental (c : List Char) :
    ibanValidL c = true ↔ LungimeTara c ∧ (∀ x ∈ c, alnum x = true) ∧ ControlIban c
      ∧ modInc (cifreIban c) = 1 := by
  rw [ibanValid_iff, IbanSpec, modInc_eq]

/-! ### Greșeli de un caracter -/

theorem num_cons (d : Nat) (t : List Nat) : num (d :: t) = d * 10 ^ t.length + num t := by
  have h := foldl_pas t d
  show List.foldl pas (pas 0 d) t = _
  rw [show pas 0 d = d by simp [pas]]
  exact h

theorem num_mid1 (a : List Nat) (d : Nat) (b : List Nat) :
    num (a ++ d :: b) = (num a * 10 + d) * 10 ^ b.length + num b := by
  rw [num_append, num_cons, List.length_cons, Nat.pow_succ]
  grind

theorem num_mid2 (a : List Nat) (d e : Nat) (b : List Nat) :
    num (a ++ d :: e :: b) = (num a * 100 + 10 * d + e) * 10 ^ b.length + num b := by
  rw [num_append, num_cons, num_cons, List.length_cons, List.length_cons, Nat.pow_succ, Nat.pow_succ]
  grind

theorem digitB (x : Char) (h : x.isDigit = true) : 48 ≤ x.toNat ∧ x.toNat ≤ 57 := by
  unfold Char.isDigit at h
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h
  have a' : (48:Nat) ≤ x.toNat := h.1
  have b' : x.toNat ≤ (57:Nat) := h.2
  exact ⟨a', b'⟩

theorem digit_lt (x : Char) (h : x.isDigit = true) : x.toNat - 48 < 10 := by
  have := digitB x h; omega

theorem digit_inj (x y : Char) (hx : x.isDigit = true) (hy : y.isDigit = true) (h : x.toNat - 48 = y.toNat - 48) :
    x = y := by
  have h1 := digitB x hx
  have h2 := digitB y hy
  exact Char.toNat_inj.mp (by omega)

theorem cifreCar_digit (x : Char) (h : x.isDigit = true) : cifreCar x = [x.toNat - 48] := by
  have h2 : valCar x = x.toNat - 48 := by simp [valCar, h]
  have h3 := digit_lt x h
  simp only [cifreCar, h2]
  simp [h3]

/-- Valoarea mod 97 a unei liste de caractere (expandate în cifre). -/
def valMod (L : List Char) : Nat := num (L.flatMap cifreCar) % 97

theorem key1 (a b p dx dy : Nat) (hp : p % 97 ≠ 0) (hlt : dx < dy) (hdy : dy < 10) :
    ((a * 10 + dx) * p + b) % 97 ≠ ((a * 10 + dy) * p + b) % 97 := by
  obtain ⟨e, rfl⟩ : ∃ e, dy = dx + e := ⟨dy - dx, by omega⟩
  have hN : (a * 10 + (dx + e)) * p + b = ((a * 10 + dx) * p + b) + e * p := by grind
  rw [hN]
  intro h
  have h0 : (e * p) % 97 = 0 := by omega
  exact prod_ne e p (by omega) (by omega) hp h0

theorem key2 (a b p dx dy : Nat) (hp : p % 97 ≠ 0) (hlt : dx < dy) (hdy : dy < 10) :
    ((a * 100 + 10 * dx + dy) * p + b) % 97 ≠ ((a * 100 + 10 * dy + dx) * p + b) % 97 := by
  obtain ⟨e, rfl⟩ : ∃ e, dy = dx + e := ⟨dy - dx, by omega⟩
  have hN : (a * 100 + 10 * (dx + e) + dx) * p + b = ((a * 100 + 10 * dx + (dx + e)) * p + b) + 9 * e * p := by grind
  rw [hN]
  intro h
  have h0 : (9 * e * p) % 97 = 0 := by omega
  exact prod9_ne e p (by omega) (by omega) hp h0

/-- Transpoziția capetelor: `dy·p + c + dx` față de `dx·p + c + dy`, cu `p = q + 1`, `q ≢ 0 (mod 97)`. -/
theorem key3 (c q dx dy : Nat) (hq : q % 97 ≠ 0) (hlt : dx < dy) (hdy : dy < 10) :
    (dx * (q + 1) + c + dy) % 97 ≠ (dy * (q + 1) + c + dx) % 97 := by
  obtain ⟨e, rfl⟩ : ∃ e, dy = dx + e := ⟨dy - dx, by omega⟩
  have hN : ((dx + e) * (q + 1) + c + dx) = (dx * (q + 1) + c + (dx + e)) + e * q := by grind
  rw [hN]
  intro h
  have h0 : (e * q) % 97 = 0 := by omega
  exact prod_ne e q (by omega) (by omega) hq h0

theorem valMod_subst (A B : List Char) (x y : Char) (hx : x.isDigit = true) (hy : y.isDigit = true) (hne : x ≠ y) :
    valMod (A ++ x :: B) ≠ valMod (A ++ y :: B) := by
  have hdx := digit_lt x hx
  have hdy := digit_lt y hy
  have hne' : x.toNat - 48 ≠ y.toNat - 48 := fun h => hne (digit_inj x y hx hy h)
  have hp := pow10_ne (B.flatMap cifreCar).length
  have e1 : ∀ d : Nat, num (A.flatMap cifreCar ++ d :: B.flatMap cifreCar) =
      (num (A.flatMap cifreCar) * 10 + d) * 10 ^ (B.flatMap cifreCar).length + num (B.flatMap cifreCar) :=
    fun d => num_mid1 _ _ _
  unfold valMod
  simp only [List.flatMap_append, List.flatMap_cons]
  rw [cifreCar_digit x hx, cifreCar_digit y hy]
  simp only [List.singleton_append]
  rw [e1, e1]
  rcases Nat.lt_or_gt_of_ne hne' with hlt | hgt
  · exact key1 _ _ _ _ _ hp hlt hdy
  · exact fun h => key1 _ _ _ _ _ hp hgt hdx h.symm

theorem valMod_transp (A B : List Char) (x y : Char) (hx : x.isDigit = true) (hy : y.isDigit = true) (hne : x ≠ y) :
    valMod (A ++ x :: y :: B) ≠ valMod (A ++ y :: x :: B) := by
  have hdx := digit_lt x hx
  have hdy := digit_lt y hy
  have hne' : x.toNat - 48 ≠ y.toNat - 48 := fun h => hne (digit_inj x y hx hy h)
  have hp := pow10_ne (B.flatMap cifreCar).length
  have e2 : ∀ d e : Nat, num (A.flatMap cifreCar ++ d :: e :: B.flatMap cifreCar) =
      (num (A.flatMap cifreCar) * 100 + 10 * d + e) * 10 ^ (B.flatMap cifreCar).length + num (B.flatMap cifreCar) :=
    fun d e => num_mid2 _ _ _ _
  unfold valMod
  simp only [List.flatMap_append, List.flatMap_cons]
  rw [cifreCar_digit x hx, cifreCar_digit y hy]
  simp only [List.singleton_append]
  rw [e2, e2]
  rcases Nat.lt_or_gt_of_ne hne' with hlt | hgt
  · exact key2 _ _ _ _ _ hp hlt hdy
  · exact fun h => key2 _ _ _ _ _ hp hgt hdx h.symm

/-! ### Rearanjarea `c[4:] + c[:4]` și greșelile pe șirul IBAN -/

theorem cifreIban_eq (c : List Char) : num (cifreIban c) % 97 = valMod (rot c) := rfl

/-- O substituție în `c` e o substituție în `rot c`, pe aceeași poziție relativă. -/
theorem rot_subst (P Q : List Char) : ∃ A B : List Char, ∀ z, rot (P ++ z :: Q) = A ++ z :: B := by
  by_cases h : 4 ≤ P.length
  · refine ⟨P.drop 4, Q ++ P.take 4, fun z => ?_⟩
    simp [rot, List.drop_append_of_le_length h, List.take_append_of_le_length h]
  · obtain ⟨m, hm⟩ : ∃ m, 4 = P.length + (m + 1) := ⟨3 - P.length, by omega⟩
    refine ⟨Q.drop m ++ P, Q.take m, fun z => ?_⟩
    simp only [rot]
    rw [hm, List.take_append, List.drop_append]
    simp [List.take_of_length_le, List.drop_of_length_le]


/-- Transpoziție adiacentă în `c`, în afara frontierei dintre `c[:4]` și `c[4:]`: rămâne adiacentă în `rot c`. -/
theorem rot_transp_adj (P Q : List Char) (hP : P.length ≠ 3) :
    ∃ A B : List Char, ∀ x y, rot (P ++ x :: y :: Q) = A ++ x :: y :: B := by
  by_cases h : 4 ≤ P.length
  · refine ⟨P.drop 4, Q ++ P.take 4, fun x y => ?_⟩
    simp [rot, List.drop_append_of_le_length h, List.take_append_of_le_length h]
  · obtain ⟨m, hm⟩ : ∃ m, 4 = P.length + (m + 2) := ⟨2 - P.length, by omega⟩
    refine ⟨Q.drop m ++ P, Q.take m, fun x y => ?_⟩
    simp only [rot]
    rw [hm, List.take_append, List.drop_append]
    simp [List.take_of_length_le, List.drop_of_length_le]

/-- Frontiera: `c[3]` și `c[4]` ajung la capetele opuse ale lui `rot c`. -/
theorem rot_transp_gr (P Q : List Char) (hP : P.length = 3) (x y : Char) :
    rot (P ++ x :: y :: Q) = y :: (Q ++ (P ++ [x])) := by
  have h4 : 4 = P.length + 1 := by omega
  simp only [rot]
  rw [h4, List.take_append, List.drop_append]
  simp [List.take_of_length_le, List.drop_of_length_le]

theorem length_flatMap_cifreCar (L : List Char) : (L.flatMap cifreCar).length ≤ 2 * L.length := by
  induction L with
  | nil => simp
  | cons c t ih =>
    simp only [List.flatMap_cons, List.length_append, List.length_cons]
    have : (cifreCar c).length ≤ 2 := by
      unfold cifreCar
      dsimp only
      split <;> simp
    omega

/-- Frontiera, restul mod 97: transpoziția capetelor `y …M… x` ↔ `x …M… y` (cifre diferite) schimbă restul
dacă expansia lui `M` are cel mult 94 de cifre (aici e cel mult 60: IBAN-ul are cel mult 34 de caractere). -/
theorem valMod_ends (M : List Char) (x y : Char) (hx : x.isDigit = true) (hy : y.isDigit = true) (hne : x ≠ y)
    (hM : (M.flatMap cifreCar).length + 1 < 96) :
    valMod (y :: (M ++ [x])) ≠ valMod (x :: (M ++ [y])) := by
  have hdx := digit_lt x hx
  have hdy := digit_lt y hy
  have hne' : x.toNat - 48 ≠ y.toNat - 48 := fun h => hne (digit_inj x y hx hy h)
  have f : ∀ d e : Nat, num (d :: (M.flatMap cifreCar ++ [e])) =
      d * 10 ^ ((M.flatMap cifreCar).length + 1) + (num (M.flatMap cifreCar) * 10 + e) := by
    intro d e
    rw [num_cons, num_mid1]
    simp [num_nil]
  have hp := pow10_ne_one ((M.flatMap cifreCar).length + 1) hM (by omega)
  have hp1 : 1 ≤ 10 ^ ((M.flatMap cifreCar).length + 1) := Nat.one_le_pow ((M.flatMap cifreCar).length + 1) 10 (by omega)
  obtain ⟨q, hq⟩ : ∃ q, 10 ^ ((M.flatMap cifreCar).length + 1) = q + 1 := ⟨10 ^ ((M.flatMap cifreCar).length + 1) - 1, by omega⟩
  have hq0 : q % 97 ≠ 0 := by omega
  unfold valMod
  simp only [List.flatMap_cons, List.flatMap_append]
  rw [cifreCar_digit x hx, cifreCar_digit y hy]
  simp only [List.singleton_append, List.flatMap_nil, List.append_nil]
  rw [f, f, hq]
  rcases Nat.lt_or_gt_of_ne hne' with hlt | hgt
  · have := key3 (num (M.flatMap cifreCar) * 10) q _ _ hq0 hlt hdy
    intro h
    apply this
    omega
  · have := key3 (num (M.flatMap cifreCar) * 10) q _ _ hq0 hgt hdx
    intro h
    apply this
    omega

/-- O singură cifră înlocuită cu alta (oriunde în IBAN, inclusiv în primele 4 caractere): dacă IBAN-ul e valid,
varianta greșită NU e validă. -/
theorem iban_substitutie (P Q : List Char) (x y : Char) (hx : x.isDigit = true) (hy : y.isDigit = true) (hne : x ≠ y)
    (h : ibanValidL (P ++ x :: Q) = true) : ibanValidL (P ++ y :: Q) = false := by
  obtain ⟨A, B, hr⟩ := rot_subst P Q
  refine Bool.eq_false_iff.mpr (fun hc => ?_)
  have h1 := (ibanValid_iff _).mp h
  have h2 := (ibanValid_iff _).mp hc
  have a1 := h1.2.2.2
  have a2 := h2.2.2.2
  rw [cifreIban_eq, hr] at a1 a2
  exact valMod_subst A B x y hx hy hne (a1.trans a2.symm)

/-- Două cifre adiacente diferite interschimbate (oriunde, inclusiv peste frontiera `c[3]`/`c[4]`, unde în
`rot c` cifrele ajung la capete): dacă IBAN-ul e valid, varianta cu transpoziție NU e validă. -/
theorem iban_transpozitie (P Q : List Char) (x y : Char) (hx : x.isDigit = true) (hy : y.isDigit = true) (hne : x ≠ y)
    (h : ibanValidL (P ++ x :: y :: Q) = true) : ibanValidL (P ++ y :: x :: Q) = false := by
  refine Bool.eq_false_iff.mpr (fun hc => ?_)
  have h1 := (ibanValid_iff _).mp h
  have h2 := (ibanValid_iff _).mp hc
  have a1 := h1.2.2.2
  have a2 := h2.2.2.2
  rw [cifreIban_eq] at a1 a2
  by_cases hP : P.length = 3
  · rw [rot_transp_gr P Q hP] at a1 a2
    have hlen := (lungimeReg_15_34 _ _ h1.1).2
    simp only [List.length_append, List.length_cons] at hlen
    have hb := length_flatMap_cifreCar (Q ++ P)
    simp only [List.length_append] at hb
    have e1 : Q ++ (P ++ [x]) = (Q ++ P) ++ [x] := by simp
    have e2 : Q ++ (P ++ [y]) = (Q ++ P) ++ [y] := by simp
    rw [e1] at a1
    rw [e2] at a2
    exact valMod_ends (Q ++ P) x y hx hy hne (by omega) (a1.trans a2.symm)
  · obtain ⟨A, B, hr⟩ := rot_transp_adj P Q hP
    rw [hr] at a1 a2
    exact valMod_transp A B x y hx hy hne (a1.trans a2.symm)

/-! ## Majuscule și minuscule: `iban_valid` și `DP_IBAN` nu depind de ele

În Python: `iban_valid` face `c.upper()` (și `int(x, 36)` nu distinge literele), iar `DP_IBAN` are
`re.IGNORECASE | re.ASCII`. Aici: `Char.toUpper` e ASCII; teoremele spun că verdictul e același pentru orice două șiruri
care diferă doar prin majuscule/minuscule. -/

theorem toNat_toUpper (c : Char) :
    (Char.toUpper c).toNat = if 97 ≤ c.toNat ∧ c.toNat ≤ 122 then c.toNat - 32 else c.toNat := by
  unfold Char.toUpper
  split
  · rename_i h
    obtain ⟨h1, h2⟩ := h
    have a : 97 ≤ c.val.toNat := by
      have := (UInt32.le_iff_toNat_le).mp h1
      simpa using this
    have b : c.val.toNat ≤ 122 := by
      have := (UInt32.le_iff_toNat_le).mp h2
      simpa using this
    have X : ('A'.val - 'a'.val).toNat = 4294967264 := by decide
    have lt := UInt32.toNat_lt c.val
    have e : (c.val + ('A'.val - 'a'.val)).toNat = c.val.toNat - 32 := by
      rw [UInt32.toNat_add, X]
      omega
    have hc : c.toNat = c.val.toNat := rfl
    show (c.val + ('A'.val - 'a'.val)).toNat = _
    have hh : 97 ≤ c.toNat ∧ c.toNat ≤ 122 := by omega
    rw [e]
    simp only [hh, and_self, ↓reduceIte]
    omega
  · rename_i h
    have : ¬ (97 ≤ c.toNat ∧ c.toNat ≤ 122) := by
      intro h'
      apply h
      constructor
      · exact (UInt32.le_iff_toNat_le).mpr (by simpa using h'.1)
      · exact (UInt32.le_iff_toNat_le).mpr (by simpa using h'.2)
    simp [this]

theorem toUpper_idem (c : Char) : Char.toUpper (Char.toUpper c) = Char.toUpper c := by
  apply Char.toNat_inj.mp
  have h1 := toNat_toUpper c
  have h2 := toNat_toUpper (Char.toUpper c)
  by_cases h : 97 ≤ c.toNat ∧ c.toNat ≤ 122
  · simp only [h, and_self, ↓reduceIte] at h1
    have h3 : ¬ (97 ≤ c.toNat - 32 ∧ c.toNat - 32 ≤ 122) := by omega
    rw [h1] at h2
    simp only [h3, ↓reduceIte] at h2
    omega
  · simp only [h, ↓reduceIte] at h1
    rw [h1] at h2
    simp only [h, ↓reduceIte] at h2
    omega

theorem isDigit_iff (c : Char) : c.isDigit = true ↔ 48 ≤ c.toNat ∧ c.toNat ≤ 57 := by
  unfold Char.isDigit
  simp only [Bool.and_eq_true, decide_eq_true_eq, Char.toNat]
  constructor
  · rintro ⟨h1, h2⟩
    exact ⟨by simpa using (UInt32.le_iff_toNat_le).mp h1, by simpa using (UInt32.le_iff_toNat_le).mp h2⟩
  · rintro ⟨h1, h2⟩
    exact ⟨(UInt32.le_iff_toNat_le).mpr (by simpa using h1), (UInt32.le_iff_toNat_le).mpr (by simpa using h2)⟩

theorem isUpper_iff (c : Char) : c.isUpper = true ↔ 65 ≤ c.toNat ∧ c.toNat ≤ 90 := by
  unfold Char.isUpper
  simp only [decide_eq_true_eq, Char.toNat]
  constructor
  · rintro ⟨h1, h2⟩
    exact ⟨by simpa using (UInt32.le_iff_toNat_le).mp h1, by simpa using (UInt32.le_iff_toNat_le).mp h2⟩
  · rintro ⟨h1, h2⟩
    exact ⟨(UInt32.le_iff_toNat_le).mpr (by simpa using h1), (UInt32.le_iff_toNat_le).mpr (by simpa using h2)⟩

theorem isLower_iff (c : Char) : c.isLower = true ↔ 97 ≤ c.toNat ∧ c.toNat ≤ 122 := by
  unfold Char.isLower
  simp only [Bool.and_eq_true, decide_eq_true_eq, Char.toNat]
  constructor
  · rintro ⟨h1, h2⟩
    exact ⟨by simpa using (UInt32.le_iff_toNat_le).mp h1, by simpa using (UInt32.le_iff_toNat_le).mp h2⟩
  · rintro ⟨h1, h2⟩
    exact ⟨(UInt32.le_iff_toNat_le).mpr (by simpa using h1), (UInt32.le_iff_toNat_le).mpr (by simpa using h2)⟩

theorem isDigit_toUpper (c : Char) : c.toUpper.isDigit = c.isDigit := by
  have hn := toNat_toUpper c
  apply Bool.eq_iff_iff.mpr
  rw [isDigit_iff, isDigit_iff, hn]
  split <;> omega

theorem isUpper_toUpper (c : Char) : c.toUpper.isUpper = (c.isUpper || c.isLower) := by
  have hn := toNat_toUpper c
  apply Bool.eq_iff_iff.mpr
  rw [isUpper_iff, Bool.or_eq_true, isUpper_iff, isLower_iff, hn]
  split <;> omega

theorem isLower_toUpper (c : Char) : c.toUpper.isLower = false := by
  have hn := toNat_toUpper c
  apply Bool.eq_false_iff.mpr
  intro h
  rw [isLower_iff, hn] at h
  split at h <;> omega

theorem valCar_toUpper (c : Char) : valCar c.toUpper = valCar c := by
  have hn := toNat_toUpper c
  unfold valCar
  rw [isDigit_toUpper, isUpper_toUpper]
  by_cases hd : c.isDigit = true
  · have := (isDigit_iff c).mp hd
    have h0 : ¬ (97 ≤ c.toNat ∧ c.toNat ≤ 122) := by omega
    simp only [h0, ↓reduceIte] at hn
    simp [hd, hn]
  · by_cases hu : c.isUpper = true
    · have := (isUpper_iff c).mp hu
      have h0 : ¬ (97 ≤ c.toNat ∧ c.toNat ≤ 122) := by omega
      simp only [h0, ↓reduceIte] at hn
      simp [hd, hu, hn]
    · by_cases hl : c.isLower = true
      · have := (isLower_iff c).mp hl
        have h0 : (97 ≤ c.toNat ∧ c.toNat ≤ 122) := by omega
        simp only [h0] at hn
        simp [hd, hu, hl, hn]
        omega
      · have h0 : ¬ (97 ≤ c.toNat ∧ c.toNat ≤ 122) := fun h => hl ((isLower_iff c).mpr h)
        simp only [h0, ↓reduceIte] at hn
        simp [hd, hu, hl, hn]

theorem alnum_toUpper (c : Char) : alnum c.toUpper = alnum c := by
  unfold alnum
  rw [isDigit_toUpper, isUpper_toUpper, isLower_toUpper]
  cases c.isDigit <;> cases c.isUpper <;> cases c.isLower <;> rfl

theorem cifreCar_toUpper (c : Char) : cifreCar c.toUpper = cifreCar c := by
  unfold cifreCar; rw [valCar_toUpper]

theorem cifreIban_toUpper (l : List Char) : cifreIban (l.map Char.toUpper) = cifreIban l := by
  unfold cifreIban rot
  rw [← List.map_drop, ← List.map_take, ← List.map_append, List.flatMap_map]
  congr 1
  funext c
  exact cifreCar_toUpper c

theorem toUpper_space : Char.toUpper ' ' = ' ' := by decide

theorem toUpper_digit (x : Char) (h : x.isDigit = true) : x.toUpper = x := by
  have := (isDigit_iff x).mp h
  have hn := toNat_toUpper x
  have h0 : ¬ (97 ≤ x.toNat ∧ x.toNat ≤ 122) := by omega
  simp only [h0, ↓reduceIte] at hn
  exact Char.toNat_inj.mp hn

theorem getD_map_toUpper (l : List Char) (i : Nat) :
    (l.map Char.toUpper).getD i ' ' = (l.getD i ' ').toUpper := by
  induction l generalizing i with
  | nil => simp [toUpper_space]
  | cons a t ih =>
    cases i with
    | zero => simp
    | succ n => rw [List.map_cons, List.getD_cons_succ, List.getD_cons_succ]; exact ih n

theorem codTara_toUpper (l : List Char) : codTara (l.map Char.toUpper) = codTara l := by
  unfold codTara
  rw [← List.map_take, List.map_map]
  congr 1
  have : (Char.toUpper ∘ Char.toUpper) = Char.toUpper := funext toUpper_idem
  rw [this]

/-- Trecerea la majuscule nu schimbă validitatea IBAN-ului. -/
theorem ibanValidL_toUpper (l : List Char) : ibanValidL (l.map Char.toUpper) = ibanValidL l := by
  unfold ibanValidL cdIban
  simp only [List.length_map, List.all_map, Function.comp_def, alnum_toUpper, cifreIban_toUpper, getD_map_toUpper,
    isDigit_toUpper, codTara_toUpper]
  generalize l.getD 2 ' ' = a
  generalize l.getD 3 ' ' = b
  by_cases ha : a.isDigit = true
  · by_cases hb : b.isDigit = true
    · simp [toUpper_digit a ha, toUpper_digit b hb]
    · simp [hb]
  · simp [ha]

/-- Orice două șiruri care diferă doar prin litere mari/mici au același verdict de validitate. -/
theorem ibanValidL_caz (l l' : List Char) (h : l.map Char.toUpper = l'.map Char.toUpper) :
    ibanValidL l = ibanValidL l' := by
  rw [← ibanValidL_toUpper l, h, ibanValidL_toUpper]

/-! ## CNP: modelul lui `cnp_valid` (graf.py) -/

/-- `"279146358279"` din Python -/
def pesos : List Nat := [2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9]

/-- `sum(int(x) * int(p) for x, p in zip(c, "279146358279"))` (zip se oprește la 12) -/
def sumaControl (d : List Nat) : Nat := (List.zipWith (· * ·) d pesos).sum

/-- `r = sum(...) % 11` -/
def restControl (d : List Nat) : Nat := sumaControl d % 11

/-- `1 if r == 10 else r` -/
def cifraControl (r : Nat) : Nat := if r == 10 then 1 else r

/-- `DP_JUDETE = {*range(1, 49), 51, 52}` -/
def judete : List Nat := List.range' 1 48 ++ [51, 52]

/-- `calendar.isleap` -/
def bisect (a : Nat) : Bool := a % 4 == 0 && (a % 100 != 0 || a % 400 == 0)

/-- `calendar.monthrange(an, luna)[1]`, pe tabel (0 în afara lunilor 1-12, unde Python ar ridica o excepție;
nu se ajunge acolo: `1 <= ll <= 12` e verificat înainte). -/
def zileLuna (an luna : Nat) : Nat :=
  [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31].getD (luna - 1) 0 + (if luna == 2 && bisect an then 1 else 0)

/-- `{"1": (1900,), …}.get(c[0], (1900, 2000))` -/
def secole (s : Nat) : List Nat :=
  if s == 1 || s == 2 then [1900] else if s == 3 || s == 4 then [1800] else if s == 5 || s == 6 then [2000]
  else [1900, 2000]

/-- `cnp_valid` pe cifre (aceeași ordine a verificărilor ca în Python nu contează: conjuncție). -/
def cnpValidCifre (d : List Nat) : Bool :=
  d.length == 13
  && decide (1 ≤ d.getD 0 0)                                                    -- DP_CNP: `[1-9]`
  && d.getD 12 0 == cifraControl (restControl d)                                -- `int(c[12]) != (1 if r == 10 else r)`
  && judete.contains (10 * d.getD 7 0 + d.getD 8 0)                             -- `int(c[7:9]) in DP_JUDETE`
  && decide (1 ≤ 10 * d.getD 3 0 + d.getD 4 0 ∧ 10 * d.getD 3 0 + d.getD 4 0 ≤ 12)   -- `1 <= ll <= 12`
  && (secole (d.getD 0 0)).any fun sec =>                                       -- `any(… for s in secole)`
       decide (1 ≤ 10 * d.getD 5 0 + d.getD 6 0
         ∧ 10 * d.getD 5 0 + d.getD 6 0 ≤ zileLuna (sec + (10 * d.getD 1 0 + d.getD 2 0)) (10 * d.getD 3 0 + d.getD 4 0))

/-- Ce primește funcția Python: un șir de 13 cifre ASCII (`DP_CNP`); aici orice șir, cu verdict fals în afara formei. -/
def cnpValid (s : String) : Bool :=
  s.toList.all Char.isDigit && cnpValidCifre (s.toList.map fun c => c.toNat - 48)

/-! ### Specificația ca propoziții separate -/

def Bisect (a : Nat) : Prop := (a % 4 = 0 ∧ a % 100 ≠ 0) ∨ a % 400 = 0

/-- Ziua `zz` există în luna `ll` a anului `an`: scrisă pe cazuri, independent de tabelul din implementare. -/
def ZiValida (an ll zz : Nat) : Prop :=
  1 ≤ zz ∧ ((ll ∈ [1, 3, 5, 7, 8, 10, 12] ∧ zz ≤ 31) ∨ (ll ∈ [4, 6, 9, 11] ∧ zz ≤ 30)
    ∨ (ll = 2 ∧ zz ≤ 28) ∨ (ll = 2 ∧ zz = 29 ∧ Bisect an))

def CifreD (d : List Nat) : Prop := ∀ x ∈ d, x < 10

def Lungime (d : List Nat) : Prop := d.length = 13
def PrimaCifra (d : List Nat) : Prop := 1 ≤ d.getD 0 0
def Judet (d : List Nat) : Prop := 10 * d.getD 7 0 + d.getD 8 0 ∈ judete
def Luna (d : List Nat) : Prop := 1 ≤ 10 * d.getD 3 0 + d.getD 4 0 ∧ 10 * d.getD 3 0 + d.getD 4 0 ≤ 12
def Data (d : List Nat) : Prop :=
  ∃ sec ∈ secole (d.getD 0 0), ZiValida (sec + (10 * d.getD 1 0 + d.getD 2 0))
    (10 * d.getD 3 0 + d.getD 4 0) (10 * d.getD 5 0 + d.getD 6 0)
def Control (d : List Nat) : Prop :=
  d.getD 12 0 = if restControl d = 10 then 1 else restControl d

theorem bisect_iff (a : Nat) : bisect a = true ↔ Bisect a := by
  simp only [bisect, Bisect, Bool.and_eq_true, Bool.or_eq_true, beq_iff_eq, bne_iff_ne, ne_eq]
  omega

theorem zileLuna_iff (an ll zz : Nat) (hl : 1 ≤ ll ∧ ll ≤ 12) :
    (1 ≤ zz ∧ zz ≤ zileLuna an ll) ↔ ZiValida an ll zz := by
  have hb := bisect_iff an
  obtain ⟨h1, h2⟩ := hl
  have : ll = 1 ∨ ll = 2 ∨ ll = 3 ∨ ll = 4 ∨ ll = 5 ∨ ll = 6 ∨ ll = 7 ∨ ll = 8 ∨ ll = 9 ∨ ll = 10 ∨ ll = 11 ∨ ll = 12 := by
    omega
  rcases this with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    by_cases hbb : bisect an = true <;>
    simp_all [zileLuna, ZiValida] <;> omega

theorem judet_iff (j : Nat) : j ∈ judete ↔ (1 ≤ j ∧ j ≤ 48) ∨ j = 51 ∨ j = 52 := by
  simp only [judete, List.mem_append, List.mem_range'_1, List.mem_cons, List.not_mem_nil, or_false]
  omega

/-- Verdictul lui `cnpValidCifre` = conjuncția celor șase condiții separate. -/
theorem cnpValidCifre_iff (d : List Nat) :
    cnpValidCifre d = true ↔ Lungime d ∧ PrimaCifra d ∧ Control d ∧ Judet d ∧ Luna d ∧ Data d := by
  have hD : Luna d → ((∃ sec ∈ secole (d.getD 0 0), 1 ≤ 10 * d.getD 5 0 + d.getD 6 0
        ∧ 10 * d.getD 5 0 + d.getD 6 0 ≤ zileLuna (sec + (10 * d.getD 1 0 + d.getD 2 0)) (10 * d.getD 3 0 + d.getD 4 0))
        ↔ Data d) := by
    intro hl
    unfold Data
    constructor
    · rintro ⟨sec, hs, h⟩
      exact ⟨sec, hs, (zileLuna_iff _ _ _ hl).mp h⟩
    · rintro ⟨sec, hs, h⟩
      exact ⟨sec, hs, (zileLuna_iff _ _ _ hl).mpr h⟩
  unfold cnpValidCifre Lungime PrimaCifra Control Judet
  simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, List.any_eq_true, Luna, cifraControl, List.contains_iff_mem, beq_iff_eq]
  constructor
  · rintro ⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, h6⟩
    exact ⟨h1, h2, h3, h4, h5, (hD h5).mp h6⟩
  · rintro ⟨h1, h2, h3, h4, h5, h6⟩
    exact ⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, (hD h5).mpr h6⟩

/-- Cifrele unui șir de caractere ASCII (`int(x)`). -/
def cifreCnp (s : String) : List Nat := s.toList.map fun c => c.toNat - 48

/-- Specificația CNP-ului, condiție cu condiție. -/
def CnpSpec (s : String) : Prop :=
  s.length = 13                                   -- lungime
  ∧ (∀ c ∈ s.toList, c.isDigit = true)            -- doar cifre ASCII
  ∧ PrimaCifra (cifreCnp s)                       -- prima cifră 1-9
  ∧ Luna (cifreCnp s) ∧ Data (cifreCnp s)         -- data nașterii validă (an bisect, secol după prima cifră)
  ∧ Judet (cifreCnp s)                            -- codul de județ în listă
  ∧ Control (cifreCnp s)                          -- cifra de control

theorem cnpValid_iff (s : String) : cnpValid s = true ↔ CnpSpec s := by
  simp only [cnpValid, Bool.and_eq_true, List.all_eq_true, cnpValidCifre_iff, Lungime, CnpSpec, cifreCnp,
    List.length_map, String.length]
  constructor
  · rintro ⟨h1, h2, h3, h4, h5, h6, h7⟩
    exact ⟨h2, h1, h3, h6, h7, h5, h4⟩
  · rintro ⟨h2, h1, h3, h6, h7, h5, h4⟩
    exact ⟨h1, h2, h3, h4, h5, h6, h7⟩

/-! ### CNP cu separatori

`graf.py` caută și CNP-uri scrise cu separatori, în grupările uzuale `S AALLZZ JJNNNC` și `S AA LL ZZ JJ NNN C`, cu
același separator peste tot (` `, `-`, `- `, ` -`, ` - `): `DP_CNP_GRUPAT`. Modelul: scoate separatorii și validează
CNP-ul de 13 cifre rămas; forma trebuie să fie exact o grupare cu un separator din listă. -/

/-- separatorii din `DP_CNP_GRUPAT` -/
def esteSep (c : Char) : Bool := c == ' ' || c == '-'

def scoateSep (l : List Char) : List Char := l.filter fun c => !esteSep c

/-- `d` împărțit în grupe de mărimile `g`, cu `sep` între grupe -/
def grupeaza : List Nat → List Char → List Char → List Char
  | [], _, _ => []
  | [n], _, d => d.take n
  | n :: m :: r, sep, d => d.take n ++ sep ++ grupeaza (m :: r) sep (d.drop n)

def grupari : List (List Nat) := [[1, 6, 6], [1, 2, 2, 2, 2, 3, 1]]
def separatori : List (List Char) := [[' '], ['-'], ['-', ' '], [' ', '-'], [' ', '-', ' ']]

/-- `DP_CNP_GRUPAT` pe un șir întreg, cu validarea lui `cnp_valid` pe cifrele adunate -/
def cnpGrupatValid (s : String) : Bool :=
  (grupari.any fun g => separatori.any fun sep => grupeaza g sep (scoateSep s.toList) == s.toList)
    && cnpValid (String.ofList (scoateSep s.toList))

/-- verdictul modelului pentru un șir întreg: CNP simplu sau grupat -/
def cnpDetect (s : String) : Bool := cnpValid s || cnpGrupatValid s

theorem scoateSep_grupeaza : ∀ (g : List Nat) (sep d : List Char), (∀ c ∈ sep, esteSep c = true) →
    (∀ c ∈ d, esteSep c = false) → scoateSep (grupeaza g sep d) = d.take g.sum
  | [], sep, d, _, _ => by simp [grupeaza, scoateSep]
  | [n], sep, d, _, hd => by
    simp only [grupeaza, scoateSep, List.sum_cons, List.sum_nil, Nat.add_zero]
    apply List.filter_eq_self.mpr
    intro c hc
    have := hd c (List.mem_of_mem_take hc)
    simp [this]
  | n :: m :: r, sep, d, hs, hd => by
    have ih := scoateSep_grupeaza (m :: r) sep (d.drop n) hs (fun c hc => hd c (List.mem_of_mem_drop hc))
    have h1 : (d.take n).filter (fun c => !esteSep c) = d.take n := by
      apply List.filter_eq_self.mpr
      intro c hc
      have := hd c (List.mem_of_mem_take hc)
      simp [this]
    have h2 : sep.filter (fun c => !esteSep c) = [] := by
      apply List.filter_eq_nil_iff.mpr
      intro c hc
      have := hs c hc
      simp [this]
    unfold scoateSep at ih ⊢
    simp only [grupeaza, List.filter_append, h1, h2, List.append_nil, ih]
    rw [List.sum_cons, ← List.take_add]
    simp

theorem esteSep_cifra (c : Char) (h : c.isDigit = true) : esteSep c = false := by
  have hb := (isDigit_iff c).mp h
  unfold esteSep
  have h1 : (c == ' ') = false := by
    cases e : (c == ' ') with
    | false => rfl
    | true =>
      have := beq_iff_eq.mp e
      subst this
      exact absurd hb (by decide)
  have h2 : (c == '-') = false := by
    cases e : (c == '-') with
    | false => rfl
    | true =>
      have := beq_iff_eq.mp e
      subst this
      exact absurd hb (by decide)
  simp [h1, h2]

theorem separatori_sunt_sep : ∀ sep ∈ separatori, ∀ c ∈ sep, esteSep c = true := by decide

theorem grupari_13 : ∀ g ∈ grupari, g.sum = 13 := by decide

/-- Validitatea formei grupate e validitatea CNP-ului fără separatori: oricare CNP valid, scris în orice grupare
cu orice separator din listă, e acceptat ca CNP grupat. -/
theorem cnpGrupatValid_grupeaza (s : String) (hv : cnpValid s = true) (g : List Nat) (hg : g ∈ grupari)
    (sep : List Char) (hsep : sep ∈ separatori) :
    cnpGrupatValid (String.ofList (grupeaza g sep s.toList)) = true := by
  have hs := (cnpValid_iff s).mp hv
  have hdig : ∀ c ∈ s.toList, esteSep c = false := fun c hc => esteSep_cifra c (hs.2.1 c hc)
  have hlen : s.toList.length = 13 := by rw [String.length_toList]; exact hs.1
  have hscoate : scoateSep (grupeaza g sep s.toList) = s.toList := by
    rw [scoateSep_grupeaza g sep s.toList (separatori_sunt_sep sep hsep) hdig, grupari_13 g hg]
    exact List.take_of_length_le (by omega)
  unfold cnpGrupatValid
  simp only [String.toList_ofList, hscoate, String.ofList_toList, Bool.and_eq_true]
  refine ⟨List.any_eq_true.mpr ⟨g, hg, List.any_eq_true.mpr ⟨sep, hsep, ?_⟩⟩, hv⟩
  simp

/-- Invers: un CNP grupat valid are, fără separatori, un CNP valid. -/
theorem cnpGrupatValid_fara_sep (s : String) (h : cnpGrupatValid s = true) :
    cnpValid (String.ofList (scoateSep s.toList)) = true := by
  unfold cnpGrupatValid at h
  exact (Bool.and_eq_true_iff.mp h).2

/-- Un CNP grupat valid are cifrele unui CNP valid și forma unei grupări: deci `cnpDetect` nu inventează CNP-uri. -/
theorem cnpGrupat_are_13_cifre (s : String) (h : cnpGrupatValid s = true) :
    (scoateSep s.toList).length = 13 ∧ ∀ c ∈ scoateSep s.toList, c.isDigit = true := by
  have hv := (cnpValid_iff _).mp (cnpGrupatValid_fara_sep s h)
  refine ⟨?_, ?_⟩
  · have := hv.1
    rw [String.length_ofList] at this
    exact this
  · intro c hc
    exact hv.2.1 c (by simpa using hc)

/-! ### Cifra de control: ce scapă la o substituție de o cifră în primele 12 -/

theorem cifraControl_lt (r : Nat) (h : r ≤ 10) : cifraControl r < 10 := by
  revert r; decide

/-- Regula „rest 10 → 1” face ca două resturi diferite să dea aceeași cifră de control DOAR pentru perechea 1 ↔ 10. -/
theorem cifraControl_eq_iff : ∀ a < 11, ∀ b < 11,
    cifraControl a = cifraControl b ↔ a = b ∨ (a = 1 ∧ b = 10) ∨ (a = 10 ∧ b = 1) := by decide

/-- Suma ponderată e liniară în poziția modificată: `zipWith` cu ponderi `ws`. -/
theorem zw_mid (ws : List Nat) (P Q : List Nat) (x : Nat) :
    (List.zipWith (· * ·) (P ++ x :: Q) ws).sum
      = (List.zipWith (· * ·) (P ++ 0 :: Q) ws).sum + x * ws.getD P.length 0 := by
  induction P generalizing ws with
  | nil =>
    cases ws with
    | nil => simp
    | cons w ws' => simp [List.zipWith_cons_cons]; grind
  | cons p P ih =>
    cases ws with
    | nil => simp
    | cons w ws' =>
      simp only [List.cons_append, List.zipWith_cons_cons, List.sum_cons, List.length_cons, List.getD_cons_succ]
      rw [ih ws']
      grind

theorem pesos_mici : ∀ i < 12, 1 ≤ pesos.getD i 0 ∧ pesos.getD i 0 < 10 := by decide

theorem mul11_ne : ∀ u < 10, ∀ w < 10, u ≠ 0 → w ≠ 0 → (u * w) % 11 ≠ 0 := by decide

/-- Substituția cifrei `x` cu `y ≠ x` pe poziția `i < 12` (greutatea `w = pesos[i]`):
restul mod 11 se schimbă ÎNTOTDEAUNA (`r ≠ r'`, fiindcă 11 nu divide nicio pondere), iar
`(r' + x·w) mod 11 = (r + y·w) mod 11`. -/
theorem rest_subst (P Q : List Nat) (x y : Nat) (hx : x < 10) (hy : y < 10) (hne : x ≠ y) (hP : P.length < 12) :
    restControl (P ++ x :: Q) ≠ restControl (P ++ y :: Q)
    ∧ (restControl (P ++ y :: Q) + x * pesos.getD P.length 0) % 11
        = (restControl (P ++ x :: Q) + y * pesos.getD P.length 0) % 11 := by
  have hw := pesos_mici P.length hP
  have hx' := zw_mid pesos P Q x
  have hy' := zw_mid pesos P Q y
  unfold restControl sumaControl
  rw [hx', hy']
  generalize (List.zipWith (· * ·) (P ++ 0 :: Q) pesos).sum = B
  generalize pesos.getD P.length 0 = w at *
  constructor
  · intro h
    rcases Nat.lt_or_gt_of_ne hne with hlt | hgt
    · obtain ⟨e, rfl⟩ : ∃ e, y = x + e := ⟨y - x, by omega⟩
      have : (e * w) % 11 ≠ 0 := mul11_ne e (by omega) w (by omega) (by omega) (by omega)
      have h2 : (B + (x + e) * w) = (B + x * w) + e * w := by grind
      rw [h2] at h
      omega
    · obtain ⟨e, rfl⟩ : ∃ e, x = y + e := ⟨x - y, by omega⟩
      have : (e * w) % 11 ≠ 0 := mul11_ne e (by omega) w (by omega) (by omega) (by omega)
      have h2 : (B + (y + e) * w) = (B + y * w) + e * w := by grind
      rw [h2] at h
      omega
  · omega

/-- Caracterizare exactă: substituția `x → y` pe o poziție din primele 12 NU e prinsă de cifra de control
(adică `cifraControl` rămâne aceeași) dacă și numai dacă resturile vechi/noi sunt exact perechea `{1, 10}`. -/
theorem substitutie_nedetectata (P Q : List Nat) (x y : Nat) (hx : x < 10) (hy : y < 10) (hne : x ≠ y)
    (hP : P.length < 12) :
    cifraControl (restControl (P ++ x :: Q)) = cifraControl (restControl (P ++ y :: Q)) ↔
      (restControl (P ++ x :: Q) = 1 ∧ restControl (P ++ y :: Q) = 10)
      ∨ (restControl (P ++ x :: Q) = 10 ∧ restControl (P ++ y :: Q) = 1) := by
  have hne' := (rest_subst P Q x y hx hy hne hP).1
  have h1 : restControl (P ++ x :: Q) < 11 := Nat.mod_lt _ (by decide)
  have h2 : restControl (P ++ y :: Q) < 11 := Nat.mod_lt _ (by decide)
  rw [cifraControl_eq_iff _ h1 _ h2]
  constructor
  · rintro (h | h | h)
    · exact absurd h hne'
    · exact Or.inl h
    · exact Or.inr h
  · rintro (h | h)
    · exact Or.inr (Or.inl h)
    · exact Or.inr (Or.inr h)

/-- Corolarul: dacă restul inițial nu e 1 sau 10, nicio substituție de o cifră în primele 12 nu scapă. -/
theorem substitutie_prinsa (P Q : List Nat) (x y : Nat) (hx : x < 10) (hy : y < 10) (hne : x ≠ y)
    (hP : P.length < 12) (hr : restControl (P ++ x :: Q) ≠ 1 ∧ restControl (P ++ x :: Q) ≠ 10) :
    cifraControl (restControl (P ++ x :: Q)) ≠ cifraControl (restControl (P ++ y :: Q)) := by
  rw [Ne, substitutie_nedetectata P Q x y hx hy hne hP]
  omega

/-! ### Densitatea fals-pozitivelor -/

/-- Pentru ORICE prefix de 12 cifre există exact o cifră de control `c < 10` care trece testul cifrei de control. -/
theorem o_singura_cifra_de_control (p : List Nat) :
    ((List.range 10).filter fun c => c == cifraControl (restControl p)).length = 1 := by
  have h : restControl p ≤ 10 := by unfold restControl; omega
  have hc := cifraControl_lt _ h
  have : (List.range 10).filter (fun c => c == cifraControl (restControl p)) = [cifraControl (restControl p)] := by
    generalize cifraControl (restControl p) = k at hc
    revert k; decide
  rw [this]; rfl


/-- `Σ_{i<n} f i` -/
def suma : Nat → (Nat → Nat) → Nat
  | 0, _ => 0
  | n + 1, f => suma n f + f n

/-- Condiția de dată a lui `cnp_valid` pe numere: prima cifră `s`, anul `yy`, luna `mm`, ziua `zz`. -/
def dataBun (s yy mm zz : Nat) : Bool :=
  decide (1 ≤ mm ∧ mm ≤ 12) && (secole s).any fun sec => decide (1 ≤ zz ∧ zz ≤ zileLuna (sec + yy) mm)

theorem suma_congr (n : Nat) (f g : Nat → Nat) (h : ∀ i < n, f i = g i) : suma n f = suma n g := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp only [suma]
    rw [ih (fun i hi => h i (by omega)), h n (by omega)]

theorem suma_zeros (n : Nat) : suma n (fun _ => 0) = 0 := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [suma]; rw [ih]

theorem suma_zero (n : Nat) (f : Nat → Nat) (h : ∀ i < n, f i = 0) : suma n f = 0 := by
  rw [suma_congr n f (fun _ => 0) h, suma_zeros]

theorem zileLuna_le (an ll : Nat) : zileLuna an ll ≤ 31 := by
  unfold zileLuna
  by_cases h : ll - 1 < 12
  · have : ll - 1 = 0 ∨ ll - 1 = 1 ∨ ll - 1 = 2 ∨ ll - 1 = 3 ∨ ll - 1 = 4 ∨ ll - 1 = 5 ∨ ll - 1 = 6 ∨ ll - 1 = 7
        ∨ ll - 1 = 8 ∨ ll - 1 = 9 ∨ ll - 1 = 10 ∨ ll - 1 = 11 := by omega
    rcases this with h | h | h | h | h | h | h | h | h | h | h | h <;> rw [h] <;> by_cases h2 : ll = 2 <;> by_cases hb : bisect an = true <;> simp_all
  · have hn : [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][ll - 1]? = none :=
      List.getElem?_eq_none (by simp; omega)
    have : [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31].getD (ll - 1) 0 = 0 := by
      simp [List.getD_eq_getElem?_getD, hn]
    rw [this]
    by_cases h2 : ll = 2 <;> by_cases hb : bisect an = true <;> simp_all

theorem count_le : ∀ M < 32, suma 32 (fun zz => if 1 ≤ zz ∧ zz ≤ M then 1 else 0) = M := by decide

/-- cel mai mare număr de zile pe pe care îl are vreun secol posibil -/
def zileMax (s yy mm : Nat) : Nat := ((secole s).map fun sec => zileLuna (sec + yy) mm).foldl max 0

theorem dataBun_eq (s yy mm zz : Nat) (hm : 1 ≤ mm ∧ mm ≤ 12) :
    dataBun s yy mm zz = decide (1 ≤ zz ∧ zz ≤ zileMax s yy mm) := by
  unfold dataBun zileMax secole
  simp only [hm, and_self, decide_true, Bool.true_and]
  split
  · simp
  · split
    · simp
    · split
      · simp
      · simp only [List.any_cons, List.any_nil, Bool.or_false, List.map_cons, List.map_nil, List.foldl_cons,
          List.foldl_nil]
        apply Bool.eq_iff_iff.mpr
        simp only [Bool.or_eq_true, decide_eq_true_eq]
        omega

theorem zileMax_le (s yy mm : Nat) : zileMax s yy mm ≤ 31 := by
  unfold zileMax secole
  split <;> (try split) <;> (try split) <;> simp [List.foldl_cons, Nat.max_le, zileLuna_le]

/-- Numărul `V` de patru-uple `(s, yy, mm, zz)` (prima cifră 1-9, an de două cifre, lună, zi) cu dată validă.
Luna se caută în 1..12 și ziua în 1..31 (în afara lor `dataBun` e fals: `zz ≤ zileLuna ≤ 31`). -/
def totalData : Nat :=
  suma 10 fun s => if s = 0 then 0 else suma 100 fun yy => suma 13 fun mm => suma 32 fun zz =>
    if dataBun s yy mm zz then 1 else 0

def totalRapid : Nat :=
  suma 10 fun s => if s = 0 then 0 else suma 100 fun yy => suma 13 fun mm =>
    if 1 ≤ mm ∧ mm ≤ 12 then zileMax s yy mm else 0

theorem contZile (s yy mm : Nat) :
    suma 32 (fun zz => if dataBun s yy mm zz then 1 else 0) = if 1 ≤ mm ∧ mm ≤ 12 then zileMax s yy mm else 0 := by
  by_cases hm : 1 ≤ mm ∧ mm ≤ 12
  · simp only [hm]
    rw [suma_congr 32 _ (fun zz => if 1 ≤ zz ∧ zz ≤ zileMax s yy mm then 1 else 0)
      (fun zz _ => by rw [dataBun_eq s yy mm zz hm]; simp)]
    exact count_le _ (by have := zileMax_le s yy mm; omega)
  · simp only [hm, ↓reduceIte]
    apply suma_zero
    intro zz _
    simp [dataBun, hm]

theorem totalData_eq : totalData = totalRapid := by
  unfold totalData totalRapid
  apply suma_congr
  intro s _
  by_cases hs : s = 0
  · simp [hs]
  · simp only [hs, ↓reduceIte]
    apply suma_congr
    intro yy _
    apply suma_congr
    intro mm _
    exact contZile s yy mm

theorem totalRapid_val : totalRapid = 328721 := by decide +kernel

/-- Numărul de coduri de județ acceptate: `10·j1 + j2` cu `j1, j2` cifre. -/
def totalJudete : Nat := suma 100 fun j => if judete.contains j then 1 else 0

theorem totalJudete_val : totalJudete = 50 := by decide +kernel

/-- `V = 328721` (cele patru bucle au 10·100·13 termeni după eliminarea zilelor: `contZile`). -/
theorem totalData_val : totalData = 328721 := by rw [totalData_eq]; exact totalRapid_val


/-! ## IBAN: forma întreagă potrivită de `DP_IBAN` și bucla de „coadă” din `date_personale` -/

/-- `[A-Z0-9]` -/
def maj09 (c : Char) : Bool := c.isDigit || c.isUpper

/-- patru caractere `[A-Z0-9]`; întoarce restul șirului -/
def patru : List Char → Option (List Char)
  | a :: b :: c :: d :: r => if maj09 a && maj09 b && maj09 c && maj09 d then some r else none
  | _ => none

/-- `[ -]?[A-Z0-9]{4}`: un grup de 4 caractere, cu un separator (spațiu sau `-`) opțional înainte; întoarce restul. -/
def grup4 : List Char → Option (List Char)
  | s :: r => if esteSep s then patru r else patru (s :: r)
  | [] => none

/-- `(?:[ -]?[A-Z0-9]{4}){0,n}`, lacom: numărul de grupe și restul. -/
def grupe4 : Nat → List Char → Nat × List Char
  | 0, l => (0, l)
  | n + 1, l =>
    match grup4 l with
    | some r => let p := grupe4 n r; (p.1 + 1, p.2)
    | none => (0, l)

/-- `(?:[ -]?[A-Z0-9]{1,3})?` urmat de sfârșitul șirului -/
def coada : List Char → Bool
  | [] => true
  | s :: r =>
    if esteSep s then decide (1 ≤ r.length ∧ r.length ≤ 3) && r.all maj09
    else decide ((s :: r).length ≤ 3) && (s :: r).all maj09

/-- Forma, pe un șir deja trecut la majuscule:
`[A-Z]{2}[ -]?\d{2}(?:[ -]?[A-Z0-9]{4}){2,7}(?:[ -]?[A-Z0-9]{1,3})?` (separator opțional și după codul de țară). -/
def ibanFormaMaj : List Char → Bool
  | a :: b :: r =>
    let r' := match r with
      | s :: t => if esteSep s then t else r
      | [] => r
    match r' with
    | c :: d :: r'' =>
      a.isUpper && b.isUpper && c.isDigit && d.isDigit
        && (let p := grupe4 7 r''; decide (2 ≤ p.1) && coada p.2)
    | _ => false
  | _ => false

/-- `DP_IBAN` (cu `re.IGNORECASE | re.ASCII`) potrivește ÎNTREGUL șir: potrivirea cu litere mici = potrivirea
șirului trecut la majuscule ASCII. Doar pentru șiruri întregi: un șir care conține IBAN-ul înconjurat de alt text
nu e modelat. -/
def ibanForma (l : List Char) : Bool := ibanFormaMaj (l.map Char.toUpper)

/-- `re.split("[ -]", m[0])` -/
def splitSp : List Char → List (List Char)
  | [] => [[]]
  | c :: r =>
    if esteSep c then [] :: splitSp r
    else match splitSp r with
      | h :: t => (c :: h) :: t
      | [] => [[c]]

/-- `date_personale`, ramura IBAN, pe un șir care e întreg potrivirea: `grupe = re.split("[ -]", m[0])`, apoi
`while grupe and not iban_valid("".join(grupe)): grupe.pop()`; găsit dacă a rămas ceva, adică dacă există un
prefix nevid de grupe cu `iban_valid`. -/
def ibanDetectL (l : List Char) : Bool :=
  let u := l.map Char.toUpper
  ibanFormaMaj u &&
    (let t := splitSp u
     (List.range t.length).any fun i => ibanValidL (List.flatten (t.take (i + 1))))

def ibanDetect (s : String) : Bool := ibanDetectL s.toList

/-- Detectarea nu depinde de litere mari/mici: orice două șiruri care diferă doar prin ele au același verdict. -/
theorem ibanDetectL_toUpper (l : List Char) : ibanDetectL (l.map Char.toUpper) = ibanDetectL l := by
  unfold ibanDetectL
  simp [List.map_map, Function.comp_def, toUpper_idem]

theorem ibanDetectL_caz (l l' : List Char) (h : l.map Char.toUpper = l'.map Char.toUpper) :
    ibanDetectL l = ibanDetectL l' := by
  rw [← ibanDetectL_toUpper l, h, ibanDetectL_toUpper]

theorem ibanForma_caz (l l' : List Char) (h : l.map Char.toUpper = l'.map Char.toUpper) :
    ibanForma l = ibanForma l' := by
  unfold ibanForma; rw [h]

/-- Puntea dintre `cnpValidCifre` și numărătoare: pe un CNP scris ca 13 cifre, doar `s`, anul, luna, ziua,
județul și cifra de control contează (cifrele de ordine `n1 n2 n3` intră doar în rest). -/
theorem cnpValidCifre_tuplu (s y1 y2 m1 m2 z1 z2 j1 j2 n1 n2 n3 c : Nat) :
    cnpValidCifre [s, y1, y2, m1, m2, z1, z2, j1, j2, n1, n2, n3, c] = true ↔
      (1 ≤ s ∧ c = cifraControl (restControl [s, y1, y2, m1, m2, z1, z2, j1, j2, n1, n2, n3, c])
        ∧ judete.contains (10 * j1 + j2) = true
        ∧ dataBun s (10 * y1 + y2) (10 * m1 + m2) (10 * z1 + z2) = true) := by
  simp [cnpValidCifre, dataBun, List.getD, and_assoc, and_left_comm, and_comm]

/-- Numărul de CNP-uri de 13 cifre acceptate = `V · 50 · 1000`: pentru fiecare `(s, an, lună, zi)` valid (V),
fiecare județ valid (50) și fiecare `n1 n2 n3` (1000), `o_singura_cifra_de_control` dă exact o cifră finală.
Produsul e factorizarea spațiului de cifre pe poziții (nemecanizată ca sumă; vezi raportul). -/
def acceptate : Nat := totalData * totalJudete * 1000

/-- Șiruri de 13 cifre cu prima cifră 1-9: `9 · 10^12`. -/
def totalSiruri : Nat := 9 * 10 ^ 12

theorem acceptate_val : acceptate = 16436050000 := by
  have h : acceptate = 328721 * 50 * 1000 := by
    unfold acceptate; rw [totalData_val, totalJudete_val]
  rw [h]

/-- Fracția de fals-pozitive pe șiruri de 13 cifre uniforme: `16 436 050 000 / 9·10^12 ≈ 0,1826 %`, în (0,18 %; 0,19 %). -/
theorem densitate_fals_pozitive :
    18 * totalSiruri < 10000 * acceptate ∧ 10000 * acceptate < 19 * totalSiruri := by
  rw [acceptate_val]
  unfold totalSiruri
  constructor <;> omega

/-! ## `audit.fara_hashuri`: hash-urile hex complete, înlocuite cu spații

Regexul Python: `(?<![^\W_])(?!(?<=\d[/.-])\d)(?:0[xX])?[0-9a-fA-F]{32,}(?![^\W_])`, înlocuit cu același număr de spații.
Modelul e pe ASCII (`\d` = 0-9, `[^\W_]` = litere și cifre ASCII). `p2 p1` sunt cele două caractere dinaintea poziției
curente din textul ORIGINAL (`'\x00'` la început: nu e nici cifră, nici alfanumeric); `k` = câte caractere ale unei
potriviri mai trebuie înlocuite. Regexul nu se rescanează în interiorul unei potriviri, nici nu citește textul înlocuit. -/

def cifraAscii (c : Char) : Bool := c.isDigit

def hex (c : Char) : Bool := c.isDigit || ('a' ≤ c && c ≤ 'f') || ('A' ≤ c && c ≤ 'F')

def sepNr (c : Char) : Bool := c == '/' || c == '.' || c == '-'

/-- Lungimea potrivirii regexului la începutul lui `l` (0 = nicio potrivire). Backtracking-ul regexului: alungirea
maximală a rulajului hex e singura care poate trece de `(?![^\W_])`, iar fără prefixul `0x` (care ar lăsa doar `0`) nu
există altă cale. -/
def lungimePotrivire (p2 p1 : Char) (l : List Char) : Nat :=
  if alnum p1 then 0
  else if cifraAscii (l.headD ' ') && sepNr p1 && cifraAscii p2 then 0
  else
    let (pre, r) : Nat × List Char :=
      match l with
      | '0' :: x :: r => if x == 'x' || x == 'X' then (2, r) else (0, l)
      | _ => (0, l)
    let n := (r.takeWhile hex).length
    if 32 ≤ n && !alnum ((r.drop n).headD ' ') then pre + n else 0

def faraHashuriAux : Nat → Char → Char → List Char → List Char
  | _, _, _, [] => []
  | k, p2, p1, c :: t =>
    if 0 < k then ' ' :: faraHashuriAux (k - 1) p1 c t
    else
      let m := lungimePotrivire p2 p1 (c :: t)
      if 0 < m then ' ' :: faraHashuriAux (m - 1) p1 c t
      else c :: faraHashuriAux 0 p1 c t

/-- `audit.fara_hashuri(text)`, pe liste de caractere ASCII. -/
def faraHashuri (l : List Char) : List Char := faraHashuriAux 0 '\x00' '\x00' l

/-- Fiecare caracter al ieșirii e cel de la aceeași poziție din intrare sau spațiu. -/
def Pastrat (o c : Char) : Prop := o = c ∨ o = ' '

/-- Listele au aceeași lungime și, pe poziții, `Pastrat` (relație proprie: `List.Forall₂` nu e în Lean core). -/
def Aliniat : List Char → List Char → Prop
  | [], [] => True
  | o :: os, c :: cs => Pastrat o c ∧ Aliniat os cs
  | _, _ => False

theorem aliniat_length : ∀ {o c : List Char}, Aliniat o c → o.length = c.length
  | [], [], _ => rfl
  | _ :: os, _ :: cs, h => by simp [aliniat_length h.2]

theorem aliniat_getElem : ∀ {o c : List Char} (h : Aliniat o c) (i : Nat) (hi : i < c.length),
    Pastrat (o[i]'(by rw [aliniat_length h]; exact hi)) c[i]
  | [], [], _, i, hi => by simp at hi
  | _ :: os, _ :: cs, h, 0, _ => by simpa using h.1
  | _ :: os, _ :: cs, h, i + 1, hi => by
    simpa using aliniat_getElem h.2 i (by simpa using hi)

theorem faraHashuriAux_aliniat (l : List Char) :
    ∀ k p2 p1, Aliniat (faraHashuriAux k p2 p1 l) l := by
  induction l with
  | nil => intro k p2 p1; simp [faraHashuriAux, Aliniat]
  | cons c t ih =>
    intro k p2 p1
    unfold faraHashuriAux
    split
    · exact ⟨Or.inr rfl, ih _ _ _⟩
    · simp only []
      split
      · exact ⟨Or.inr rfl, ih _ _ _⟩
      · exact ⟨Or.inl rfl, ih _ _ _⟩

/-- Fiecare caracter al ieșirii e cel din intrare de pe aceeași poziție sau un spațiu (și cele două liste sunt
de aceeași lungime). -/
theorem faraHashuri_aliniat (l : List Char) : Aliniat (faraHashuri l) l :=
  faraHashuriAux_aliniat l 0 '\x00' '\x00'

/-- Lungimea se păstrează: pozițiile și numerele de linie din `audit.py` rămân aceleași. -/
theorem faraHashuri_length (l : List Char) : (faraHashuri l).length = l.length :=
  aliniat_length (faraHashuri_aliniat l)

/-- Pozițional: `out[i] = in[i]` sau `out[i] = ' '`, pentru orice `i` din intrare. -/
theorem faraHashuri_getElem (l : List Char) (i : Nat) (h : i < l.length) :
    (faraHashuri l)[i]'(by rw [faraHashuri_length]; exact h) = l[i] ∨
    (faraHashuri l)[i]'(by rw [faraHashuri_length]; exact h) = ' ' :=
  aliniat_getElem (faraHashuri_aliniat l) i h

end DatePersonale
end Superboris
