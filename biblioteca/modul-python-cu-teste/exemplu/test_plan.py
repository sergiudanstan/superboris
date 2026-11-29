"""Teste de acceptare pentru plan.py, scrise din specificatie (plan.py nu exista inca).

BLOC DE CONTRACT (praguri si alegeri fixate de teste)
- Importul `import plan` e la nivel de modul: fara plan.py, rularea pica cu
  "No module named 'plan'" (asta verifica runner-ul).
- CLI: se ruleaza cu `sys.executable plan.py <fisier>`, din alt director de lucru
  decat cel al modulului; plan.py e cautat langa acest fisier de test.
- Timeout subproces: 30 s.

PESTE CONTRACT (specificatia lasa deschis sau formuleaza altfel; testul fixeaza):
- Sortarea id-urilor din `ciclu:` e sortare de siruri (lexicografica): "t10" < "t2".
- O sarcina care depinde de ea insasi e ciclu: `ciclu: a`.
- La eroare, stderr CONTINE mesajul exact (nu se cere egalitate, ca sa nu
  depinda de prefixe sau de newline); stdout e exact gol.
- Dependentele pot trimite spre sarcini definite mai tarziu in lista.
- `durata` None si `-1` sunt invalide (nu sunt int strict pozitiv).
- Ieseirea CLI e JSON parsabil; formatarea (spatii, indentare) nu e fixata.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

import plan
from plan import planifica

AICI = os.path.dirname(os.path.abspath(__file__))
PLAN_PY = os.path.join(AICI, "plan.py")


def s(id, durata=1, depinde=(), resursa="r"):
    return {"id": id, "durata": durata, "depinde": list(depinde), "resursa": resursa}


def mesaj(sarcini):
    with_ = None
    try:
        planifica(sarcini)
    except ValueError as e:
        with_ = str(e)
    return with_


def pornire(rezultat):
    return {p["id"]: (p["start"], p["sfarsit"]) for p in rezultat}


class TestValidare(unittest.TestCase):
    def assertEroare(self, sarcini, text):
        with self.assertRaises(ValueError) as c:
            planifica(sarcini)
        self.assertEqual(str(c.exception), text)

    # 1. id duplicat
    def test_id_duplicat(self):
        self.assertEroare([s("a"), s("b"), s("a")], "id duplicat: a")

    def test_id_duplicat_primul_in_ordinea_listei(self):
        # a,b,b,a: primul element care repeta un id e al treilea (b)
        self.assertEroare([s("a"), s("b"), s("b"), s("a")], "id duplicat: b")

    def test_duplicat_inaintea_duratei(self):
        self.assertEroare([s("a", 0), s("b"), s("b")], "id duplicat: b")

    def test_duplicat_inaintea_dependentei_necunoscute(self):
        self.assertEroare([s("a", 1, ["zz"]), s("b"), s("b")], "id duplicat: b")

    def test_duplicat_inaintea_ciclului(self):
        self.assertEroare([s("a", 1, ["b"]), s("b", 1, ["a"]), s("c"), s("c")],
                          "id duplicat: c")

    # 2. durata
    def test_durata_invalida_valori(self):
        for rau in (True, False, 2.0, "3", 0, -1, None):
            with self.subTest(durata=rau):
                self.assertEroare([s("a"), s("x", rau)], "durata invalida: x")

    def test_durata_valida_minima(self):
        self.assertEqual(len(planifica([s("a", 1)])), 1)

    def test_durata_prima_invalida_in_ordinea_listei(self):
        self.assertEroare([s("a"), s("b", 0), s("c", -1)], "durata invalida: b")

    def test_durata_inaintea_dependentei_necunoscute(self):
        # a are dependenta necunoscuta, dar b are durata invalida: durata se verifica intai
        self.assertEroare([s("a", 1, ["zz"]), s("b", 0)], "durata invalida: b")

    def test_durata_inaintea_ciclului(self):
        self.assertEroare([s("a", 1, ["b"]), s("b", 1, ["a"]), s("c", 0)],
                          "durata invalida: c")

    # 3. dependenta necunoscuta
    def test_dependenta_necunoscuta(self):
        self.assertEroare([s("a", 1, ["q"])], "dependenta necunoscuta: a -> q")

    def test_dependenta_necunoscuta_prima_din_depinde(self):
        self.assertEroare([s("b"), s("a", 1, ["b", "y", "z"])],
                          "dependenta necunoscuta: a -> y")

    def test_dependenta_necunoscuta_prima_sarcina_din_lista(self):
        self.assertEroare([s("a", 1, ["p"]), s("b", 1, ["o"])],
                          "dependenta necunoscuta: a -> p")

    def test_dependenta_necunoscuta_inaintea_ciclului(self):
        self.assertEroare([s("a", 1, ["b"]), s("b", 1, ["a"]), s("c", 1, ["zz"])],
                          "dependenta necunoscuta: c -> zz")

    # 4. ciclu
    def test_ciclu_doua(self):
        self.assertEroare([s("a", 1, ["b"]), s("b", 1, ["a"])], "ciclu: a, b")

    def test_ciclu_trei(self):
        self.assertEroare([s("a", 1, ["c"]), s("b", 1, ["a"]), s("c", 1, ["b"])],
                          "ciclu: a, b, c")

    def test_ciclu_autodependenta(self):
        self.assertEroare([s("a", 1, ["a"])], "ciclu: a")

    def test_ciclu_include_sarcinile_blocate_aval_nu_cele_din_amonte(self):
        # a<->b ciclu; c depinde de a (blocata); d liber; e liber, iar b depinde de e (amonte)
        sarcini = [s("a", 1, ["b"]), s("b", 1, ["a", "e"]), s("c", 1, ["a"]),
                   s("d"), s("e")]
        self.assertEroare(sarcini, "ciclu: a, b, c")

    def test_ciclu_sortat_crescator_nu_in_ordinea_listei(self):
        sarcini = [s("z", 1, ["m"]), s("m", 1, ["a"]), s("a", 1, ["z"])]
        self.assertEroare(sarcini, "ciclu: a, m, z")

    def test_ciclu_sortare_de_siruri(self):
        sarcini = [s("t2", 1, ["t10"]), s("t10", 1, ["t2"])]
        self.assertEroare(sarcini, "ciclu: t10, t2")

    def test_ciclu_doua_cicluri_disjuncte(self):
        sarcini = [s("d", 1, ["c"]), s("c", 1, ["d"]), s("b", 1, ["a"]), s("a", 1, ["b"])]
        self.assertEroare(sarcini, "ciclu: a, b, c, d")

    def test_eroare_este_valueerror_exact_text(self):
        self.assertEqual(mesaj([s("a"), s("a")]), "id duplicat: a")


class TestPlanificare(unittest.TestCase):
    def test_lista_goala(self):
        self.assertEqual(planifica([]), [])

    def test_o_sarcina_chei_exacte(self):
        r = planifica([s("a", 4, [], "m1")])
        self.assertEqual(r, [{"id": "a", "start": 0, "sfarsit": 4, "resursa": "m1"}])

    def test_returneaza_lista(self):
        self.assertIsInstance(planifica([s("a")]), list)

    def test_dependenta_pe_alta_resursa(self):
        r = pornire(planifica([s("a", 2, [], "r1"), s("b", 3, ["a"], "r2")]))
        self.assertEqual(r, {"a": (0, 2), "b": (2, 5)})

    def test_dependenta_definita_mai_tarziu_in_lista(self):
        r = pornire(planifica([s("b", 3, ["a"], "r2"), s("a", 2, [], "r1")]))
        self.assertEqual(r, {"a": (0, 2), "b": (2, 5)})

    def test_pornire_exact_cand_dependenta_se_termina(self):
        # dependenta terminata la t=3 => gata la t=3 (cel mult t)
        r = pornire(planifica([s("a", 3, [], "r1"), s("b", 1, ["a"], "r2")]))
        self.assertEqual(r["b"], (3, 4))

    def test_astepta_dependenta_cea_mai_lunga(self):
        r = pornire(planifica([s("a", 2, [], "r1"), s("b", 5, [], "r2"),
                               s("c", 1, ["a", "b"], "r3")]))
        self.assertEqual(r["c"], (5, 6))

    def test_resursa_eliberata_la_t_e_libera_la_t(self):
        r = pornire(planifica([s("x", 2, [], "r"), s("y", 2, [], "r")]))
        self.assertEqual(sorted(r.values()), [(0, 2), (2, 4)])

    def test_resursa_o_singura_sarcina_odata(self):
        r = planifica([s("a", 3), s("b", 3), s("c", 3)])
        intervale = sorted((p["start"], p["sfarsit"]) for p in r)
        self.assertEqual(intervale, [(0, 3), (3, 6), (6, 9)])

    def test_resurse_diferite_in_paralel(self):
        r = pornire(planifica([s("a", 3, [], "r1"), s("b", 3, [], "r2")]))
        self.assertEqual(r, {"a": (0, 3), "b": (0, 3)})

    def test_egalitate_completa_id_crescator(self):
        r = pornire(planifica([s("y", 2), s("x", 2)]))
        self.assertEqual(r, {"x": (0, 2), "y": (2, 4)})

    def test_rang_decide_inaintea_id(self):
        # q are urmas lung (rang 6) => primul, desi p < q la id
        r = pornire(planifica([s("p", 1, [], "r"), s("q", 1, [], "r"),
                               s("s", 5, ["q"], "r2")]))
        self.assertEqual(r["q"], (0, 1))
        self.assertEqual(r["p"], (1, 2))

    def test_rang_foloseste_maximul_dependentilor(self):
        # a: dependenti b,c (durata 3 fiecare) => rang 4 (max), nu 7 (suma); w rang 5 intai
        r = pornire(planifica([s("a", 1, [], "r"), s("w", 5, [], "r"),
                               s("b", 3, ["a"], "r2"), s("c", 3, ["a"], "r3")]))
        self.assertEqual(r["w"], (0, 5))
        self.assertEqual(r["a"], (5, 6))

    def test_rang_nu_foloseste_minimul_dependentilor(self):
        # a: dependenti b(1) si c(5) => rang 6 (max), nu 2 (min); z are rang 3
        r = pornire(planifica([s("a", 1, [], "r"), s("z", 3, [], "r"),
                               s("b", 1, ["a"], "r2"), s("c", 5, ["a"], "r3")]))
        self.assertEqual(r["a"], (0, 1))
        self.assertEqual(r["z"], (1, 4))

    def test_rang_tranzitiv(self):
        # a -> b -> c: rang a = 1+1+5 = 7 > rang w = 6
        r = pornire(planifica([s("a", 1, [], "r"), s("w", 6, [], "r"),
                               s("b", 1, ["a"], "r2"), s("c", 5, ["b"], "r3")]))
        self.assertEqual(r["a"], (0, 1))
        self.assertEqual(r["w"], (1, 7))

    def test_rang_include_durata_proprie(self):
        # u: durata 4 fara dependenti (rang 4); v: durata 1 cu dependent durata 2 (rang 3)
        r = pornire(planifica([s("v", 1, [], "r"), s("u", 4, [], "r"),
                               s("k", 2, ["v"], "r2")]))
        self.assertEqual(r["u"], (0, 4))
        self.assertEqual(r["v"], (4, 5))

    def test_egalitate_de_rang_durata_descrescatoare(self):
        # ambele rang 3; b are durata 3, a durata 1 (+ dependent 2). a<b la id, dar b primul
        r = pornire(planifica([s("a", 1, [], "r"), s("b", 3, [], "r"),
                               s("s", 2, ["a"], "r2")]))
        self.assertEqual(r["b"], (0, 3))
        self.assertEqual(r["a"], (3, 4))

    def test_sarcina_blocata_nu_opreste_urmatoarele(self):
        # b asteapta r1 (ocupata de a); c pe r2 porneste la 0
        r = pornire(planifica([s("a", 5, [], "r1"), s("b", 4, [], "r1"),
                               s("c", 1, [], "r2")]))
        self.assertEqual(r, {"a": (0, 5), "b": (5, 9), "c": (0, 1)})

    def test_fara_lookahead_sarcina_de_prioritate_mica_porneste_daca_resursa_e_libera(self):
        # high devine gata la 2; low (rang 10) deja ruleaza pe r de la 0
        r = pornire(planifica([s("d", 2, [], "r2"), s("high", 1, ["d"], "r"),
                               s("low", 10, [], "r")]))
        self.assertEqual(r["low"], (0, 10))
        self.assertEqual(r["high"], (10, 11))

    def test_sarcina_gata_astepta_eliberarea_resursei(self):
        # b gata la 1, r ocupata pana la 4 => porneste la 4
        r = pornire(planifica([s("a", 1, [], "r2"), s("b", 1, ["a"], "r"),
                               s("c", 4, [], "r")]))
        self.assertEqual(r["c"], (0, 4))
        self.assertEqual(r["b"], (4, 5))

    def test_doua_sarcini_gata_la_acelasi_t_aceeasi_resursa_una_porneste(self):
        r = pornire(planifica([s("a", 2, [], "r2"), s("b", 3, ["a"], "r"),
                               s("c", 2, ["a"], "r")]))
        # rang b=3, c=2 => b intai
        self.assertEqual(r["b"], (2, 5))
        self.assertEqual(r["c"], (5, 7))

    def test_asteptatorul_vechi_cu_rang_mic_cedeaza_noului_venit(self):
        # rang a=3, d=3, y=2, x=1; x asteapta r de la 0, y gata la 1; la t=3 y (rang 2) inaintea lui x
        r = pornire(planifica([s("a", 3, [], "r"), s("x", 1, [], "r"),
                               s("d", 1, [], "r2"), s("y", 2, ["d"], "r")]))
        self.assertEqual(r, {"a": (0, 3), "d": (0, 1), "y": (3, 5), "x": (5, 6)})

    def test_asteptatorul_vechi_cu_rang_mare_trece_inaintea_noului_venit(self):
        # rang a=6, x=5, d=2, y=1; x asteapta r de la 0, y gata la 1; la t=6 x (rang 5) inaintea lui y
        r = pornire(planifica([s("a", 6, [], "r"), s("x", 5, [], "r"),
                               s("d", 1, [], "r2"), s("y", 1, ["d"], "r")]))
        self.assertEqual(r, {"a": (0, 6), "d": (0, 1), "x": (6, 11), "y": (11, 12)})

    def test_ordinea_iesirii_start_apoi_id(self):
        sarcini = [s("z", 1, [], "r1"), s("b", 2, ["z"], "r2"),
                   s("c", 1, [], "r3"), s("a", 1, ["z"], "r4")]
        r = planifica(sarcini)
        self.assertEqual([(p["start"], p["id"]) for p in r],
                         [(0, "c"), (0, "z"), (1, "a"), (1, "b")])

    def test_sfarsit_este_start_plus_durata_si_resursa_pastrata(self):
        sarcini = [s("a", 3, [], "m1"), s("b", 4, ["a"], "m2")]
        for p in planifica(sarcini):
            original = next(x for x in sarcini if x["id"] == p["id"])
            self.assertEqual(p["sfarsit"] - p["start"], original["durata"])
            self.assertEqual(p["resursa"], original["resursa"])
            self.assertEqual(set(p), {"id", "start", "sfarsit", "resursa"})

    def test_scenariu_romb(self):
        sarcini = [s("a", 3, [], "R1"), s("b", 2, ["a"], "R1"),
                   s("c", 4, ["a"], "R2"), s("d", 1, ["b", "c"], "R1"),
                   s("e", 2, [], "R2")]
        r = planifica(sarcini)
        self.assertEqual(r, [
            {"id": "a", "start": 0, "sfarsit": 3, "resursa": "R1"},
            {"id": "e", "start": 0, "sfarsit": 2, "resursa": "R2"},
            {"id": "b", "start": 3, "sfarsit": 5, "resursa": "R1"},
            {"id": "c", "start": 3, "sfarsit": 7, "resursa": "R2"},
            {"id": "d", "start": 7, "sfarsit": 8, "resursa": "R1"},
        ])

    def test_toate_dependentele_respectate_si_resursele_fara_suprapunere(self):
        sarcini = [s("a", 2, [], "r1"), s("b", 3, ["a"], "r1"), s("c", 1, ["a"], "r2"),
                   s("d", 2, ["b", "c"], "r2"), s("e", 4, [], "r2"), s("f", 1, ["e"], "r1")]
        r = planifica(sarcini)
        p = pornire(r)
        for x in sarcini:
            for d in x["depinde"]:
                self.assertGreaterEqual(p[x["id"]][0], p[d][1])
        for res in ("r1", "r2"):
            iv = sorted(p[x["id"]] for x in sarcini if x["resursa"] == res)
            for (s1, e1), (s2, e2) in zip(iv, iv[1:]):
                self.assertGreaterEqual(s2, e1)


class TestLiniaDeComanda(unittest.TestCase):
    def rulare(self, continut):
        with tempfile.TemporaryDirectory() as d:
            cale = os.path.join(d, "intrare.json")
            with open(cale, "w") as f:
                json.dump(continut, f)
            return subprocess.run([sys.executable, PLAN_PY, cale], cwd=d,
                                  capture_output=True, text=True, timeout=30)

    def test_cli_succes(self):
        sarcini = [s("a", 3, [], "R1"), s("b", 2, ["a"], "R1"),
                   s("c", 4, ["a"], "R2"), s("d", 1, ["b", "c"], "R1"),
                   s("e", 2, [], "R2")]
        p = self.rulare(sarcini)
        self.assertEqual(p.returncode, 0, p.stderr)
        iesire = json.loads(p.stdout)
        self.assertEqual(set(iesire), {"plan", "durata_totala"})
        self.assertEqual(iesire["plan"], planifica(sarcini))
        self.assertEqual(iesire["durata_totala"], 8)

    def test_cli_durata_totala_cel_mai_mare_sfarsit(self):
        # cel mai mare sfarsit nu e al ultimei sarcini din plan (ordonat dupa start)
        sarcini = [s("a", 9, [], "r1"), s("b", 1, [], "r2"), s("c", 1, ["b"], "r2")]
        p = self.rulare(sarcini)
        self.assertEqual(p.returncode, 0, p.stderr)
        iesire = json.loads(p.stdout)
        self.assertEqual(iesire["durata_totala"], 9)

    def test_cli_lista_goala(self):
        p = self.rulare([])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), {"plan": [], "durata_totala": 0})

    def test_cli_erori(self):
        cazuri = [
            ([s("a"), s("a")], "id duplicat: a"),
            ([s("a", 2.0)], "durata invalida: a"),
            ([s("a", 1, ["q"])], "dependenta necunoscuta: a -> q"),
            ([s("a", 1, ["b"]), s("b", 1, ["a"]), s("c", 1, ["a"])], "ciclu: a, b, c"),
        ]
        for sarcini, text in cazuri:
            with self.subTest(text=text):
                p = self.rulare(sarcini)
                self.assertEqual(p.returncode, 2)
                self.assertEqual(p.stdout, "")
                self.assertIn(text, p.stderr)


if __name__ == "__main__":
    unittest.main()
