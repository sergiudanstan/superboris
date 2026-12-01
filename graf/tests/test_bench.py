"""Banca de evaluare (`graf.py bench`): metricile unei rulări, comparația între versiuni, porțile de acceptare
ale sarcinilor de referință și o rulare cap-coadă pe herdr-ul fals."""
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

GRAF = Path(__file__).resolve().parent.parent
REPO = GRAF.parent
BANCA = GRAF / "bench"
SARCINI = ("calc_py", "patrulater_html", "nota_md")


@pytest.fixture
def bench(tmp_path, monkeypatch):
    b = importlib.import_module("bench")
    monkeypatch.setattr(b, "ISTORIC", tmp_path / "istoric.jsonl")
    return b


def scrie_istoric(f, randuri):
    f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in randuri), encoding="utf-8")


def rand(versiune, sarcina, accept=True, minute=2.0, iteratii=None, **kw):
    return {"t": "2026-11-27T10:00:00", "versiune": versiune, "sarcina": sarcina, "accept": accept, "cod": 0,
            "minute": minute, "iteratii": iteratii or {"a": 1}, "predari": 0, "agenti": ["slab"], "meta": 0, **kw}


# ---------- metricile, din _graf/ ----------
def test_metricile_se_citesc_dupa_nume_din_stare_si_jurnal(bench, tmp_path):
    gd = tmp_path / "r" / "_graf"
    (gd / "log").mkdir(parents=True)
    stare = {"porniri": 1, "final": "2026-11-27T10:12:30", "predari": [
                 {"motiv": "epuizat", "de_la": "codex", "nod": "b", "t": "x"},
                 {"nod": "b", "de_la": "grok", "motiv": "lent", "t": "y"}],
             "noduri": {"b": {"agenti": ["grok", "claude-sonnet", "codex"], "status": "aprobat", "iter": 2},
                        "a": {"status": "aprobat", "iter": 1, "agenti": ["codex", "agy"]}},
             "start": "2026-11-27T10:00:00"}
    (gd / "stare.json").write_text(json.dumps(stare), encoding="utf-8")
    ev = [{"ev": "pornire", "nod": "_graf", "t": "2026-11-27T10:00:00"},
          {"nod": "a", "t": "2026-11-27T10:01:00", "ev": "meta_start", "declansator": "esuat", "k": 1},
          {"t": "2026-11-27T10:02:00", "ev": "meta_decizie", "nod": "a", "agent": "claude-opus-xhigh"},
          {"t": "2026-11-27T10:03:00", "nod": "_meta", "declansator": "sistem", "ev": "meta_start", "k": 2}]
    (gd / "log" / "evenimente.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ev), encoding="utf-8")
    m = bench.metrici(tmp_path / "r")
    assert m["minute"] == 12.5
    assert m["iteratii"] == {"a": 1, "b": 2}
    assert m["predari"] == 2
    assert m["agenti"] == ["agy", "claude-sonnet", "codex", "grok"]
    assert m["meta"] == 2


def test_metricile_unei_rulari_fara_graf_sunt_goale(bench, tmp_path):
    m = bench.metrici(tmp_path)
    assert m == {"minute": None, "iteratii": {}, "predari": 0, "agenti": [], "meta": 0}


# ---------- compara ----------
def test_compara_fara_date_iese_cu_2(bench, capsys):
    assert bench.main(["compara"]) == 2
    scrie_istoric(bench.ISTORIC, [rand("0.2.27", "calc_py")])  # o singură versiune: nu are cu ce compara
    assert bench.main(["compara"]) == 2
    assert bench.main(["compara", "--fata-de", "0.1.0"]) == 2


def test_compara_fara_regresie_iese_cu_0(bench, capsys):
    scrie_istoric(bench.ISTORIC, [rand("0.2.27", "calc_py", minute=2.0), rand("0.2.27", "nota_md", accept=False),
                                  rand("0.2.28", "calc_py", minute=2.9), rand("0.2.28", "nota_md")])
    assert bench.main(["compara"]) == 0
    out = capsys.readouterr().out
    assert "0.2.27" in out and "0.2.28" in out and "calc_py" in out


def test_compara_sarcina_care_trecea_si_acum_pica_e_regresie(bench, capsys):
    scrie_istoric(bench.ISTORIC, [rand("0.2.27", "calc_py"), rand("0.2.27", "nota_md"),
                                  rand("0.2.28", "calc_py"), rand("0.2.28", "nota_md", accept=False)])
    assert bench.main(["compara"]) == 1
    assert "REGRESIE" in capsys.readouterr().out


def test_compara_timp_median_cu_peste_50_la_suta_mai_mare_e_regresie(bench):
    vechi = [rand("0.2.27", "calc_py", minute=x) for x in (2.0, 4.0, 3.0)]
    scrie_istoric(bench.ISTORIC, vechi + [rand("0.2.28", "calc_py", minute=x) for x in (4.4, 5.0, 1.0)])
    assert bench.main(["compara"]) == 0  # mediana 4.4 față de 3.0: +47%, încă nu
    # cu n >= 3 mediana singură nu ajunge: cuartilele trebuie să fie și separate (test_bench_repeta.py)
    scrie_istoric(bench.ISTORIC, vechi + [rand("0.2.28", "calc_py", minute=x) for x in (4.6, 4.8, 5.0)])
    assert bench.main(["compara"]) == 1


def test_compara_mai_multe_iteratii_in_total_e_regresie(bench):
    """O singură iterație în plus e zgomotul obișnuit al agenților (revizia PR #38): regresie e doar peste o iterație
    și peste 25% în plus."""
    scrie_istoric(bench.ISTORIC, [rand("0.2.27", "calc_py", iteratii={"a": 1}),
                                  rand("0.2.28", "calc_py", iteratii={"a": 2})])
    assert bench.main(["compara"]) == 0
    scrie_istoric(bench.ISTORIC, [rand("0.2.27", "calc_py", iteratii={"a": 1}),
                                  rand("0.2.28", "calc_py", iteratii={"a": 3})])
    assert bench.main(["compara"]) == 1


def test_compara_fata_de_o_versiune_data_si_ordinea_semver(bench):
    # 0.2.10 e mai nouă decât 0.2.9, deși vine prima în fișier
    scrie_istoric(bench.ISTORIC, [rand("0.2.10", "calc_py"), rand("0.2.9", "calc_py", accept=False),
                                  rand("0.2.8", "calc_py")])
    assert bench.main(["compara"]) == 0                       # 0.2.10 față de 0.2.9
    assert bench.main(["compara", "--fata-de", "0.2.8"]) == 0  # trecea și trece
    scrie_istoric(bench.ISTORIC, [rand("0.2.10", "calc_py", accept=False), rand("0.2.8", "calc_py")])
    assert bench.main(["compara", "--fata-de", "0.2.8"]) == 1



def test_compara_citeste_istoricul_dat_cu_optiunea_istoric(bench, tmp_path):
    # livrarea rulează din worktree, iar istoricul comun e al copiei instalate
    f = tmp_path / "instalat" / "istoric.jsonl"
    f.parent.mkdir()
    scrie_istoric(f, [rand("0.2.27", "calc_py"), rand("0.2.28", "calc_py", accept=False)])
    assert bench.main(["compara"]) == 2                               # istoricul implicit e gol
    assert bench.main(["compara", "--istoric", str(f)]) == 1


# ---------- porțile de acceptare ----------
CALC_BUN = """
def add(a, b):
    return a + b


def mul(a, b):
    return a * b


def div(a, b):
    if b == 0:
        raise ZeroDivisionError("împărțire la 0")
    return a / b
"""
CALC_GRESIT = CALC_BUN.replace("return a / b", "return a // b")   # împărțire întreagă: 1/4 dă 0

HTML_BUN = """<!doctype html>
<html lang="ro"><head><meta charset="utf-8"><title>Patrulater</title>
<style>circle{cursor:grab}</style></head>
<body>
<svg id="scena" width="400" height="300" viewBox="0 0 400 300">
  <polygon id="patrulater" points="50,50 250,50 250,150 50,150" fill="#acf" stroke="#036"/>
  <circle id="v0" r="8"/><circle id="v1" r="8"/><circle id="v2" r="8"/><circle id="v3" r="8"/>
</svg>
<p>Aria: <span id="aria"></span></p>
<script>
const svg = document.getElementById('scena'), poli = document.getElementById('patrulater');
let P = poli.getAttribute('points').trim().split(/\\s+/).map(p => p.split(',').map(Number));
function aria() {
  let s = 0;
  for (let i = 0; i < 4; i++) { const [x1, y1] = P[i], [x2, y2] = P[(i + 1) % 4]; s += x1 * y2 - x2 * y1; }
  return Math.abs(s) / 2;
}
function deseneaza() {
  poli.setAttribute('points', P.map(p => p.join(',')).join(' '));
  P.forEach((p, i) => { const c = document.getElementById('v' + i); c.setAttribute('cx', p[0]); c.setAttribute('cy', p[1]); });
  document.getElementById('aria').textContent = aria().toFixed(2);
}
let tras = -1;
P.forEach((_, i) => document.getElementById('v' + i).addEventListener('pointerdown', () => { tras = i; }));
svg.addEventListener('pointermove', e => {
  if (tras < 0) return;
  const r = svg.getBoundingClientRect();
  P[tras] = [e.clientX - r.left, e.clientY - r.top];
  deseneaza();
});
window.addEventListener('pointerup', () => { tras = -1; });
deseneaza();
</script>
</body></html>
"""
HTML_CDN = HTML_BUN.replace("<script>", '<script src="https://cdn.example.com/d3.js"></script>\n<script>', 1)
HTML_TREI = HTML_BUN.replace('points="50,50 250,50 250,150 50,150"', 'points="50,50 250,50 250,150"')
HTML_ARIA_GRESITA = HTML_BUN.replace("return Math.abs(s) / 2;", "return Math.abs(s);")   # uită împărțirea la 2

NOTA_BUNA = """# Nota: SQLite sau JSON pentru utilitarul local

## Context
Utilitarul ține câteva sute de înregistrări pe mașina utilizatorului.

## Opțiuni
| Opțiune | Avantaje | Dezavantaje |
|---|---|---|
| SQLite | interogări, tranzacții | un fișier binar |
| JSON | se citește direct | rescris întreg la fiecare salvare |

## Decizie
Alegem SQLite, din biblioteca standard.

## Consecințe
Datele se migrează o singură dată, la prima pornire.
"""
NOTA_FARA_DECIZIE = NOTA_BUNA.replace("## Decizie\nAlegem SQLite, din biblioteca standard.\n\n", "")
NOTA_TABEL_STRICAT = NOTA_BUNA.replace("|---|---|---|\n", "")


def poarta(sarcina, tmp_path, fisiere):
    acc = BANCA / sarcina / "accept.py"
    assert acc.is_file(), f"lipsește {acc}"
    for nume, text in fisiere.items():
        (tmp_path / nume).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nume).write_text(text, encoding="utf-8")
    r = subprocess.run([sys.executable, "-B", str(acc)], cwd=tmp_path, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    return r.returncode, r.stdout + r.stderr


def are_playwright():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


@pytest.mark.parametrize("sarcina,fisiere", [
    ("calc_py", {"calc.py": CALC_BUN}),
    ("patrulater_html", {"index.html": HTML_BUN}),
    ("nota_md", {"NOTA.md": NOTA_BUNA}),
])
def test_poarta_accepta_un_rezultat_corect(sarcina, fisiere, tmp_path):
    cod, out = poarta(sarcina, tmp_path, fisiere)
    assert cod == 0, out


@pytest.mark.parametrize("sarcina,fisiere", [
    ("calc_py", {"calc.py": CALC_GRESIT}),
    ("calc_py", {}),                                    # modulul lipsește
    ("patrulater_html", {"index.html": HTML_CDN}),
    ("patrulater_html", {"index.html": HTML_TREI}),
    ("nota_md", {"NOTA.md": NOTA_FARA_DECIZIE}),
    ("nota_md", {"NOTA.md": NOTA_TABEL_STRICAT}),
])
def test_poarta_respinge_un_rezultat_gresit_plauzibil(sarcina, fisiere, tmp_path):
    cod, out = poarta(sarcina, tmp_path, fisiere)
    assert cod != 0, out


@pytest.mark.skipif(not are_playwright(), reason="Playwright cu Chromium nu e disponibil")
def test_poarta_html_respinge_aria_gresita_in_browser(tmp_path):
    cod, out = poarta("patrulater_html", tmp_path, {"index.html": HTML_ARIA_GRESITA})
    assert cod != 0 and "aria" in out.lower(), out


@pytest.mark.parametrize("sarcina", SARCINI)
def test_sarcina_de_referinta_e_un_graf_mic_si_valid(sarcina, tmp_path):
    d = BANCA / sarcina
    assert (d / "README.md").is_file()
    g = yaml.safe_load((d / "graf.yaml").read_text(encoding="utf-8"))
    r = g["rulare"]
    assert (r["meta"], r["aprobare"], r["critic_final"], r.get("revizie_plan", False)) == ("la_probleme", False, False, False)
    assert 1 <= len(g["noduri"]) <= 2 and not any(n.get("depinde_de") for n in g["noduri"])
    # graful validat cu dir în folderul temporar, ca `bench run`
    r["dir"] = str(tmp_path)
    (tmp_path / "graf.yaml").write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    p = subprocess.run([sys.executable, "-B", str(GRAF / "scripts" / "graf.py"), "valideaza", str(tmp_path / "graf.yaml")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert p.returncode == 0 and "OK" in p.stdout, p.stdout + p.stderr


def test_istoricul_bancii_poate_fi_comis_si_nu_are_randuri_inventate():
    """Un rând real de `bench run` poate intra în git; fiecare rând arată folderul rulării reale (`dir`), versiunea și
    ora. Primele rânduri sunt ale experimentului A/B din 01.12.2026 (CITESTE.md)."""
    assert "graf/bench/istoric.jsonl" not in (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    f = REPO / "graf" / "bench" / "istoric.jsonl"
    if f.exists():
        randuri = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        assert randuri and all({"t", "versiune", "sarcina", "accept", "dir"} <= set(r) for r in randuri)
    nota = (REPO / "graf" / "bench" / "CITESTE.md").read_text(encoding="utf-8")
    assert "Nu se comit rânduri inventate" in nota


# ---------- bench run, cap-coadă pe herdr-ul fals ----------
def sarcina_de_test(banca, accept_ok=True):
    d = banca / "proba"
    d.mkdir(parents=True)
    g = {"rulare": {"nume": "proba", "dir": "~/nu-aici", "sarcina": "Scrie x.txt.", "echipa": [],
                    "aprobare": False, "meta": "la_probleme", "critic_final": False},
         "noduri": [{"id": "x", "tip": "cod", "brief": "Scrie x.txt.", "iesiri": ["x.txt"], "verificare": "test -f x.txt"}]}
    (d / "graf.yaml").write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    (d / "accept.py").write_text("import pathlib, sys\nsys.exit(0 if pathlib.Path('x.txt').read_text().strip() == "
                                 f"{'ok' if accept_ok else 'altceva'!r} else 1)\n", encoding="utf-8")
    (d / "README.md").write_text("Sarcină de test.\n", encoding="utf-8")


def test_bench_run_ruleaza_sarcina_si_scrie_randul_in_istoric(m, monkeypatch, tmp_path):
    b = importlib.import_module("bench")
    monkeypatch.setattr(b, "BENCH", tmp_path / "banca")
    monkeypatch.setattr(b, "ISTORIC", tmp_path / "banca" / "istoric.jsonl")
    sarcina_de_test(tmp_path / "banca")
    assert m.cli("bench", "run", "--sarcina", "proba", "--dir", tmp_path / "rulari") == 0
    [r] = [json.loads(l) for l in b.ISTORIC.read_text(encoding="utf-8").splitlines()]
    versiune = json.loads((REPO / "superboris/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    assert (r["versiune"], r["sarcina"], r["accept"], r["cod"]) == (versiune, "proba", True, 0)
    assert r["iteratii"] == {"x": 1} and r["predari"] == 0 and r["meta"] == 0
    assert r["agenti"] == ["mediu", "slab"]           # builderul slab, criticul mediu (altă familie)
    assert isinstance(r["minute"], float) and r["t"]
    [rul] = list((tmp_path / "rulari").iterdir())    # folderul rulării e nou, cu graful copiat și `dir` corect
    assert rul.name.startswith("proba-") and (rul / "x.txt").exists()
    g = yaml.safe_load((rul / "_graf" / "graf.yaml").read_text(encoding="utf-8"))
    assert Path(g["rulare"]["dir"]) == rul


def test_bench_run_cu_poarta_picata_scrie_accept_fals_si_iese_cu_1(m, monkeypatch, tmp_path):
    b = importlib.import_module("bench")
    monkeypatch.setattr(b, "BENCH", tmp_path / "banca")
    monkeypatch.setattr(b, "ISTORIC", tmp_path / "banca" / "istoric.jsonl")
    sarcina_de_test(tmp_path / "banca", accept_ok=False)
    assert m.cli("bench", "run", "--dir", tmp_path / "rulari") == 1
    [r] = [json.loads(l) for l in b.ISTORIC.read_text(encoding="utf-8").splitlines()]
    assert r["accept"] is False and r["cod"] == 0     # runner-ul a aprobat, poarta independentă nu


def test_bench_run_in_afara_herdr_nu_scrie_nimic(m, monkeypatch, tmp_path):
    b = importlib.import_module("bench")
    monkeypatch.setattr(b, "BENCH", tmp_path / "banca")
    monkeypatch.setattr(b, "ISTORIC", tmp_path / "banca" / "istoric.jsonl")
    monkeypatch.delenv("HERDR_ENV")
    sarcina_de_test(tmp_path / "banca")
    assert m.cli("bench", "run", "--dir", tmp_path / "rulari") not in (0, None)
    assert not b.ISTORIC.exists()


# ---------- sarcinile grele: teste_<modul> → <modul>, poartă ascunsă ----------
SARCINI_GRELE = {"tva_py": "tva", "plan_py": "plan", "delta_py": "delta"}
REFERINTE = Path(__file__).resolve().parent / "referinte_banca"
# (sarcina, capcana, text din soluția de referință, înlocuire): fiecare variantă e greșită plauzibil și poarta o prinde
MUTANTI_GREI = [
    ("tva_py", "rotunjirea bancherului", ".quantize(DOI, ROUND_HALF_UP)", ".quantize(DOI)"),
    ("tva_py", "fără separator de mii", 't.replace(".", "").replace(",", ".")', 't.replace(",", ".")'),
    ("tva_py", "liniile goale nu se numără", "    for n, linie in enumerate(linii, 1):",
     "    linii = [l for l in linii if l.strip()]\n    for n, linie in enumerate(linii, 1):"),
    ("tva_py", "BOM necitit", "utf-8-sig", "utf-8"),
    ("tva_py", "ieșirea 1 la eroare", "sys.exit(2)", "sys.exit(1)"),
    ("tva_py", "ghilimele ignorate", 'next(csv.reader([linie], delimiter=";"))', 'linie.split(";")'),
    ("tva_py", "antet în ordine fixă", "set(campuri) != COLOANE", "campuri != ['produs', 'cantitate', 'pret_unitar', 'cota']"),
    ("plan_py", "fără durata la egalitate", '(-rang[i], -S[i]["durata"], i)', "(-rang[i], i)"),
    ("plan_py", "rangul e doar durata", 'S[i]["durata"] + max((r(u) for u in urmasi[i]), default=0)', 'S[i]["durata"]'),
    ("plan_py", "resursa eliberată la t e ocupată", "if liber.get(res, 0) <= t:", "if liber.get(res, -1) < t:"),
    ("plan_py", "ciclul fără sarcinile din aval", 'raise ValueError("ciclu: " + ", ".join(sorted(ramase)))',
     'raise ValueError("ciclu: " + ", ".join(sorted(i for i in ramase if i in set().union(*ramase.values()))))'),
    ("plan_py", "True trece drept durată", "if type(d) is not int or d <= 0:", "if not isinstance(d, int) or d <= 0:"),
    ("delta_py", "limitele articulare în radiani", "if not (TMIN <= ti <= TMAX):", "if not (TMIN <= math.radians(ti) <= TMAX):"),
    ("delta_py", "profil fără limita de jerk", "    D = q1 - q0\n", "    D = q1 - q0\n    jmax = jmax * 1000.0\n"),
    ("delta_py", "pick inaccesibil sărit în tăcere", "        qK, qKs = ik(*k), ik(*_sus(k))\n",
     "        try:\n            qK, qKs = ik(*k), ik(*_sus(k))\n        except Exception:\n            continue\n"),
    ("delta_py", "durata dată de axa 1, nu de cea mai lentă", "dmax = max(abs(x) for x in d)",
     "dmax = abs(d[0]) or max(abs(x) for x in d)"),
]


def referinta(sarcina):
    """Fișierele soluției de referință, cale → text: un modul (`tva.py`) sau un pachet (`delta/…`)."""
    modul = SARCINI_GRELE[sarcina]
    if (REFERINTE / modul).is_dir():
        return {f"{modul}/{f.name}": f.read_text(encoding="utf-8") for f in sorted((REFERINTE / modul).glob("*.py"))}
    return {f"{modul}.py": (REFERINTE / f"{modul}.py").read_text(encoding="utf-8")}


@pytest.mark.parametrize("sarcina", SARCINI_GRELE)
def test_poarta_grea_accepta_solutia_de_referinta(sarcina, tmp_path):
    cod, out = poarta(sarcina, tmp_path, referinta(sarcina))
    assert cod == 0, out


@pytest.mark.parametrize("sarcina,capcana,vechi,nou", MUTANTI_GREI, ids=[m[1] for m in MUTANTI_GREI])
def test_poarta_grea_respinge_varianta_gresita(sarcina, capcana, vechi, nou, tmp_path):
    fisiere = referinta(sarcina)
    unde = [c for c, t in fisiere.items() if vechi in t]
    assert len(unde) == 1, f"mutantul „{capcana}” trebuie să se potrivească într-un singur fișier al referinței: {unde}"
    fisiere[unde[0]] = fisiere[unde[0]].replace(vechi, nou)
    cod, out = poarta(sarcina, tmp_path, fisiere)
    assert cod != 0, f"{capcana}: poarta a trecut\n{out}"


@pytest.mark.parametrize("sarcina", SARCINI_GRELE)
def test_poarta_grea_respinge_modulul_lipsa(sarcina, tmp_path):
    cod, out = poarta(sarcina, tmp_path, {})
    assert cod != 0 and "lipsește" in out, out


@pytest.mark.parametrize("sarcina", SARCINI_GRELE)
def test_sarcina_grea_e_un_graf_pe_module_valid_cu_specificatia_in_fiecare_brief(sarcina, tmp_path):
    d, modul = BANCA / sarcina, SARCINI_GRELE[sarcina]
    assert (d / "README.md").is_file()
    spec = (d / "SPEC.md").read_text(encoding="utf-8")
    g = yaml.safe_load((d / "graf.yaml").read_text(encoding="utf-8"))
    r = g["rulare"]
    assert (r["meta"], r["aprobare"], r.get("revizie_plan", False)) == ("la_probleme", False, False)
    assert [n["id"] for n in g["noduri"]] == [f"teste_{modul}", modul]
    assert all(spec in n["brief"] for n in g["noduri"]), "SPEC.md și briefurile s-au despărțit"
    assert g["noduri"][1]["protejat"] == g["noduri"][0]["iesiri"]
    r["dir"] = str(tmp_path)
    (tmp_path / "graf.yaml").write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    p = subprocess.run([sys.executable, "-B", str(GRAF / "scripts" / "graf.py"), "valideaza", str(tmp_path / "graf.yaml")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert p.returncode == 0 and "OK" in p.stdout, p.stdout + p.stderr


@pytest.mark.parametrize("sarcina", SARCINI_GRELE)
def test_verificarea_nodului_de_teste_cere_modulul_lipsa(sarcina, tmp_path):
    """Verificarea lui teste_<modul> trece doar dacă testele importă modulul care încă lipsește (ca în graf_exemplu)."""
    modul = SARCINI_GRELE[sarcina]
    g = yaml.safe_load((BANCA / sarcina / "graf.yaml").read_text(encoding="utf-8"))
    test, verif = g["noduri"][0]["iesiri"][0], g["noduri"][0]["verificare"]
    (tmp_path / test).write_text(f"import unittest\nimport {modul}\n\n\nclass T(unittest.TestCase):\n"
                                 "    def test_a(self):\n        self.assertTrue(True)\n", encoding="utf-8")
    assert subprocess.run(verif, shell=True, cwd=tmp_path).returncode == 0
    (tmp_path / test).write_text("import unittest\n", encoding="utf-8")   # teste care nu ating modulul: verificarea pică
    assert subprocess.run(verif, shell=True, cwd=tmp_path).returncode != 0
