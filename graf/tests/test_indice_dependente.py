"""Comportamentul închiderii dependențelor după indexarea muchiilor inverse."""
import random

import graf


def _referinta(noduri, surse):
    vazute = set(surse)
    while True:
        noi = {i for i, n in noduri.items() if vazute.intersection(graf.lista(n.get("depinde_de")))}
        if noi <= vazute:
            return vazute - surse
        vazute |= noi


def test_consumatori_coincid_cu_scanarea_determinista():
    rng = random.Random(1837)
    for _ in range(100):
        ids = [str(i) for i in range(20)]
        n = {i: {"depinde_de": rng.choices(ids, k=rng.randrange(5))} for i in ids}
        surse = set(rng.sample(ids + ["absent"], rng.randrange(5)))
        assert graf.consumatori(n, surse) == _referinta(n, surse)


def test_inrudite_nu_include_ramura_surora():
    n = {"a": {}, "b": {"depinde_de": "a"}, "c": {"depinde_de": ["a"]},
         "d": {"depinde_de": ["b", "c"]}, "e": {}}
    assert graf.inrudite(n, "b") == {"a", "d"}
    assert graf.inrudite(n, "e") == set()


def test_latimea_si_avertismentele_pastreaza_ordinea(tmp_path):
    n = {"b": {"depinde_de": ["a"], "intrari": ["b.txt"]},
         "a": {"iesiri": ["b.txt", "c.txt"]},
         "c": {"depinde_de": ["a", "a"], "intrari": ["c.txt"]}}
    r = graf.probleme_paralelism(n, tmp_path, max_taburi=1)
    assert r == {"erori": [], "latime": [1, 2], "avertismente": [
        "a poate fi împărțit: b citește b.txt, iar c citește c.txt, părți diferite ale ieșirilor lui a",
        "lățimea maximă 2 depășește max_taburi 1"]}
