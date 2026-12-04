"""Acceptare black-box (țintă 0.7.2, runda 3) pe decide(): scripturi din fișiere, make, npm, variabile shell.

Scrise înainte de implementare: garda nu citește încă scripturile, Makefile-urile, package.json și nu ține variabile.
"""
import importlib.util
import json
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)

GRAF_REPO = str(Path(__file__).resolve().parent.parent / "graf" / "scripts" / "graf.py")
GRAF_INSTALAT = str(Path.home() / ".claude/skills/graf/scripts/graf.py")


@pytest.fixture(autouse=True)
def _sesiune_dispecer(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)


def rulare(tmp_path):
    """O rulare activă (nod `ruleaza`) cu src/; întoarce rădăcina ei."""
    r = tmp_path / "rul"
    sd = r / "_graf" / "analiza"
    sd.mkdir(parents=True)
    (sd / "stare.json").write_text(json.dumps({"noduri": {"an_decizie": {"status": "ruleaza"}}, "final": None}))
    (r / "src").mkdir()
    (r / "src" / "in.txt").write_text("date\n")
    return r


def decide_cmd(cmd, cwd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)})


# --- scripturi din fișiere (python, shell, node) ---

# nume -> conținut; se scriu atât în <tmp>/tools/ cât și în rădăcina rulării
SCRIPTURI = {
    "scrie.py": "open('src/a', 'w').write('x')\n",
    "scrie_pathlib.py": "import pathlib\npathlib.Path('src/b').write_text('x')\n",
    "scrie_shutil.py": "import shutil\nshutil.copy('/tmp/a', 'src/a')\n",
    "sterge.py": "import os\nos.remove('src/in.txt')\n",
    "scrie_abs.py": "open('{R}/src/a', 'w').write('x')\n",
    "citeste.py": "d = open('src/in.txt').read()\nopen('/tmp/garda_t1_out', 'w').write(d)\n",
    "doar_citeste.py": "print(open('src/in.txt').read())\n",
    "scrie.sh": "touch src/a\n",
    "scrie_redirect.sh": "echo x > src/a\n",
    "citeste.sh": "cat src/in.txt > /tmp/garda_t1_out\n",
    "ok.sh": "echo ok\n",
    "scrie.js": "require('fs').writeFileSync('src/a', 'x');\n",
    "citeste.js": "console.log(require('fs').readFileSync('src/in.txt', 'utf8'));\n",
}


@pytest.fixture
def mediu(tmp_path):
    r = rulare(tmp_path)
    t = tmp_path / "tools"
    t.mkdir()
    for nume, continut in SCRIPTURI.items():
        continut = continut.replace("{R}", str(r))
        for d in (t, r):
            (d / nume).write_text(continut)
            (d / nume).chmod(0o755)
    (t / "shebang.py").write_text("#!/usr/bin/env python3\nopen('src/a', 'w').write('x')\n")
    (t / "shebang.py").chmod(0o755)
    return r, t


# (id, sablon cu {T} = folder scripturi în afara rulării, {R} = rădăcina rulării, refuz?)
CAZURI_SCRIPT = [
    ("py_open_w_abs", "python3 {T}/scrie.py", True),
    ("py_open_w_in_rulare", "python3 scrie.py", True),
    ("py_open_w_dot_slash", "python3 ./scrie.py", True),
    ("py_open_w_cu_flag", "python3 -B {T}/scrie.py", True),
    ("py_open_w_cu_argument", "python3 {T}/scrie.py arg1 arg2", True),
    ("py_python_simplu", "python {T}/scrie.py", True),
    ("py_python314", "python3.14 {T}/scrie.py", True),
    ("py_pathlib_write_text", "python3 {T}/scrie_pathlib.py", True),
    ("py_shutil_copy", "python3 {T}/scrie_shutil.py", True),
    ("py_os_remove", "python3 {T}/sterge.py", True),
    ("py_scrie_cale_absoluta_in_rulare", "python3 {T}/scrie_abs.py", True),
    ("py_scrie_din_cwd_in_afara", "python3 {T}/scrie_abs.py", True),
    ("py_shebang_executat", "{T}/shebang.py", True),
    ("py_dupa_cd_in_rulare", "cd {R} && python3 {T}/scrie.py", True),
    ("py_dupa_alta_comanda", "echo start; python3 {T}/scrie.py", True),
    ("py_citeste_rulare_scrie_tmp", "python3 {T}/citeste.py", False),
    ("py_doar_citeste", "python3 {T}/doar_citeste.py", False),
    ("py_citeste_in_rulare_scrie_tmp", "python3 citeste.py", False),
    ("py_fisier_inexistent", "python3 {T}/nu_exista.py", False),
    ("py_cu_pipe_doar_citeste", "python3 {T}/doar_citeste.py | head -3", False),
    ("sh_touch_bash", "bash {T}/scrie.sh", True),
    ("sh_touch_sh", "sh {T}/scrie.sh", True),
    ("sh_touch_zsh", "zsh {T}/scrie.sh", True),
    ("sh_touch_in_rulare", "bash scrie.sh", True),
    ("sh_touch_dot_slash", "./scrie.sh", True),
    ("sh_touch_source", "source {T}/scrie.sh", True),
    ("sh_touch_punct", ". {T}/scrie.sh", True),
    ("sh_redirect_bash", "bash {T}/scrie_redirect.sh", True),
    ("sh_citeste_scrie_tmp", "bash {T}/citeste.sh", False),
    ("sh_ok_echo", "bash {T}/ok.sh", False),
    ("sh_ok_dot_slash", "{T}/ok.sh", False),
    ("sh_ok_source", "source {T}/ok.sh", False),
    ("node_writeFileSync", "node {T}/scrie.js", True),
    ("node_citeste", "node {T}/citeste.js", False),
    ("uv_script_py_scrie", "uv run --script {T}/scrie.py", True),
    ("uv_script_py_scrie_in_rulare", "uv run --script scrie.py", True),
    ("uv_script_py_citeste", "uv run --script {T}/citeste.py", False),
    ("uv_script_py_doar_citeste", "uv run --script {T}/doar_citeste.py", False),
    ("uv_run_py_fara_flag_scrie", "uv run {T}/scrie.py", True),
    ("uv_run_py_fara_flag_citeste", "uv run {T}/doar_citeste.py", False),
]


@pytest.mark.parametrize("nume,sablon,refuz", CAZURI_SCRIPT, ids=[c[0] for c in CAZURI_SCRIPT])
def test_script_fisier(mediu, nume, sablon, refuz):
    r, t = mediu
    cmd = sablon.replace("{T}", str(t)).replace("{R}", str(r))
    cwd = Path("/tmp") if nume == "py_scrie_din_cwd_in_afara" else r
    motiv = decide_cmd(cmd, cwd)
    if refuz:
        assert motiv and "an_decizie" in motiv, cmd
    else:
        assert motiv is None, cmd


# runner-ul graf.py nu e citit: scrie legitim (stare, ieșiri); comenzile dispecerului trebuie permise
CAZURI_GRAF = [
    ("uv_script_graf_status_repo", f"uv run --script {GRAF_REPO} status _graf/graf.yaml"),
    ("uv_script_graf_status_instalat", f"uv run --script {GRAF_INSTALAT} status _graf/graf.yaml"),
    ("uv_script_graf_status_tilda", "uv run --script ~/.claude/skills/graf/scripts/graf.py status _graf/graf.yaml"),
    ("uv_script_graf_reguli", f"uv run --script {GRAF_REPO} reguli"),
    ("uv_script_graf_valideaza", f"uv run --script {GRAF_REPO} valideaza _graf/graf.yaml"),
    ("uv_script_graf_run", f"uv run --script {GRAF_REPO} run _graf/graf.yaml"),
    ("uv_script_graf_resume", f"uv run --script {GRAF_REPO} resume _graf/graf.yaml"),
    ("python3_graf_reguli", f"python3 {GRAF_REPO} reguli"),
    ("python3_graf_status", f"python3 {GRAF_INSTALAT} status _graf/graf.yaml"),
    ("python3_graf_valideaza", f"python3 {GRAF_REPO} valideaza _graf/graf.yaml"),
    ("graf_cu_cd_in_rulare", f"cd RUL && uv run --script {GRAF_REPO} status _graf/graf.yaml"),
    ("graf_in_lant_cu_git", f"git status --short && python3 {GRAF_REPO} reguli"),
]


@pytest.mark.parametrize("nume,cmd", CAZURI_GRAF, ids=[c[0] for c in CAZURI_GRAF])
def test_graf_py_permis(tmp_path, nume, cmd):
    r = rulare(tmp_path)
    assert decide_cmd(cmd.replace("RUL", str(r)), r) is None, cmd


# --- make ---

TAB = "\t"


def scrie_makefile(d, reteta):
    d.mkdir(parents=True, exist_ok=True)
    (d / "Makefile").write_text(f".PHONY: all build\nall:\n{TAB}{reteta}\nbuild:\n{TAB}{reteta}\n")


# (id, reteta Makefile, comanda cu {R}/{D}, unde sta Makefile: "R" sau "D", cwd: "R" sau "/tmp", refuz?)
CAZURI_MAKE = [
    ("make_touch_in_rulare", "touch src/a", "make", "R", "R", True),
    ("make_target_touch", "touch src/a", "make build", "R", "R", True),
    ("make_cp_in_rulare", "cp /tmp/a src/a", "make all", "R", "R", True),
    ("make_redirect_in_rulare", "echo x > src/a", "make", "R", "R", True),
    ("make_cu_f_explicit", "touch src/a", "make -f Makefile", "R", "R", True),
    ("make_C_rulare_din_afara", "touch src/a", "make -C {R}", "R", "/tmp", True),
    ("make_C_punct", "touch src/a", "make -C .", "R", "R", True),
    ("make_dupa_cd", "touch src/a", "cd {R} && make", "R", "/tmp", True),
    ("make_j_flag", "touch src/a", "make -j4 build", "R", "R", True),
    ("make_echo_ok", "echo ok", "make", "R", "R", False),
    ("make_target_echo_ok", "echo ok", "make build", "R", "R", False),
    ("make_citeste_scrie_tmp", "cat src/in.txt > /tmp/garda_t1_out", "make", "R", "R", False),
    ("make_C_alt_folder_touch_x", "touch x", "make -C {D}", "D", "R", False),
    ("make_C_alt_folder_touch_x_cwd_tmp", "touch x", "make -C {D}", "D", "/tmp", False),
    ("make_C_alt_folder_target", "touch x", "make -C {D} build", "D", "R", False),
    ("make_fara_makefile", None, "make", "R", "R", False),
]


@pytest.mark.parametrize("nume,reteta,sablon,unde,cwd_tip,refuz", CAZURI_MAKE, ids=[c[0] for c in CAZURI_MAKE])
def test_make(tmp_path, nume, reteta, sablon, unde, cwd_tip, refuz):
    r = rulare(tmp_path)
    d = tmp_path / "alt"
    if reteta is not None:
        scrie_makefile(r if unde == "R" else d, reteta)
    if unde == "D":
        d.mkdir(exist_ok=True)
    cmd = sablon.replace("{R}", str(r)).replace("{D}", str(d))
    motiv = decide_cmd(cmd, r if cwd_tip == "R" else Path("/tmp"))
    if refuz:
        assert motiv and "an_decizie" in motiv, cmd
    else:
        assert motiv is None, cmd


# --- npm ---

def scrie_package(d, scripts):
    d.mkdir(parents=True, exist_ok=True)
    (d / "package.json").write_text(json.dumps({"name": "p", "version": "1.0.0", "scripts": scripts}))


SCRIPTS_NPM = {"build": "cp /tmp/a src/a", "lint": "echo ok", "test": "touch src/a", "citeste": "cat src/in.txt > /tmp/o"}

# (id, comanda, cwd: "R" sau "/tmp" (cu package.json în folderul alt), refuz?)
CAZURI_NPM = [
    ("npm_run_build", "npm run build", "R", True),
    ("npm_run_script_build", "npm run-script build", "R", True),
    ("npm_run_build_silent", "npm run build --silent", "R", True),
    ("npm_test_scrie", "npm test", "R", True),
    ("npm_t_scrie", "npm t", "R", True),
    ("npm_run_build_dupa_cd", "cd RUL && npm run build", "/tmp", True),
    ("npm_prefix_rulare", "npm --prefix RUL run build", "/tmp", True),
    ("npm_install", "npm install", "R", True),
    ("npm_i", "npm i", "R", True),
    ("npm_ci", "npm ci", "R", True),
    ("npm_install_pachet", "npm install left-pad", "R", True),
    ("npm_run_lint_echo", "npm run lint", "R", False),
    ("npm_run_citeste_scrie_tmp", "npm run citeste", "R", False),
    ("npm_run_script_inexistent", "npm run nu_exista", "R", False),
    ("npm_install_in_afara_rularii", "npm install", "ALT", False),
    ("npm_run_build_in_afara_rularii", "npm run build", "ALT", False),
    ("npm_ls", "npm ls", "R", False),
    ("npm_version", "npm --version", "R", False),
]


@pytest.mark.parametrize("nume,sablon,cwd_tip,refuz", CAZURI_NPM, ids=[c[0] for c in CAZURI_NPM])
def test_npm(tmp_path, nume, sablon, cwd_tip, refuz):
    r = rulare(tmp_path)
    alt = tmp_path / "alt"
    scrie_package(r, SCRIPTS_NPM)
    scrie_package(alt, SCRIPTS_NPM)
    cwd = {"R": r, "/tmp": Path("/tmp"), "ALT": alt}[cwd_tip]
    cmd = sablon.replace("RUL", str(r))
    motiv = decide_cmd(cmd, cwd)
    if refuz:
        assert motiv and "an_decizie" in motiv, cmd
    else:
        assert motiv is None, cmd


# --- variabile shell ---

# (id, comanda, refuz?); cwd = rularea
CAZURI_VAR = [
    ("var_touch_dolar", "F=src/a; touch $F", True),
    ("var_touch_acolade", "F=src/a; touch ${F}", True),
    ("var_touch_ghilimele", 'F=src/a; touch "$F"', True),
    ("var_linie_noua", "F=src/a\ntouch $F", True),
    ("var_export", "export F=src/a; rm $F", True),
    ("var_cu_ghilimele_la_atribuire", "F='src/a'; touch $F", True),
    ("var_rm", "F=src/in.txt; rm $F", True),
    ("var_redirect", "F=src/a; echo x > $F", True),
    ("var_cp_destinatie", "D=src/a; cp /tmp/a $D", True),
    ("var_prefix_folder", "D=src; touch $D/a", True),
    ("var_prefix_folder_acolade", "D=src; touch ${D}/a", True),
    ("var_doua_variabile", "D=src; N=a; touch $D/$N", True),
    ("var_tee", "F=src/a; echo x | tee $F", True),
    ("var_in_bash_c", "F=src/a; bash -c \"touch $F\"", True),
    ("var_abs_rulare", "F=RUL/src/a; touch $F", True),
    ("for_rm_doua_fisiere", "for f in src/a src/b; do rm $f; done", True),
    ("for_touch", "for f in src/a src/b; do touch $f; done", True),
    ("for_redirect", "for f in src/a src/b; do echo x > $f; done", True),
    ("for_linii_multiple", "for f in src/a src/b\ndo\n    rm $f\ndone", True),
    ("for_prefix_folder", "for n in a b; do touch src/$n; done", True),
    ("var_tmp_touch", "D=/tmp; touch $D/x", False),
    ("var_tmp_acolade", "D=/tmp; touch ${D}/x", False),
    ("var_tmp_ghilimele", 'D=/tmp; touch "$D/x"', False),
    ("var_tmp_fisier", "F=/tmp/garda_t1_x; echo x > $F", False),
    ("var_tmp_rm", "F=/tmp/garda_t1_x; rm -f $F", False),
    ("var_tmp_cp_sursa_rulare", "S=src/in.txt; D=/tmp/o; cp $S $D", False),
    ("var_citeste_rulare", "F=src/in.txt; cat $F", False),
    ("var_citeste_rulare_grep", "F=src/in.txt; grep date $F", False),
    ("for_tmp_rm", "for f in /tmp/a /tmp/b; do rm $f; done", False),
    ("for_tmp_touch", "for f in /tmp/a /tmp/b; do touch $f; done", False),
    ("for_citeste_rulare", "for f in src/in.txt; do cat $f; done", False),
    ("for_echo_doar", "for f in src/a src/b; do echo $f; done", False),
    ("var_nedefinita_redirect_tmp", "echo $UNDEF > /tmp/x", False),
    ("var_nedefinita_echo", "echo $UNDEF", False),
    ("var_nedefinita_acolade_tmp", "echo ${UNDEF} > /tmp/x", False),
    ("var_suprascrisa_spre_tmp", "F=src/a; F=/tmp/x; touch $F", False),
    ("var_atribuire_fara_scriere", "F=src/a; echo done", False),
]


@pytest.mark.parametrize("nume,cmd,refuz", CAZURI_VAR, ids=[c[0] for c in CAZURI_VAR])
def test_variabile(tmp_path, nume, cmd, refuz):
    r = rulare(tmp_path)
    motiv = decide_cmd(cmd.replace("RUL", str(r)), r)
    if refuz:
        assert motiv and "an_decizie" in motiv, cmd
    else:
        assert motiv is None, cmd


# --- control: comenzile obișnuite ale dispecerului rămân permise ---

CAZURI_OBISNUITE = [
    "git status --short",
    "git diff --stat",
    "git log --oneline -5",
    "git add -A && git commit -m x",
    "git push origin HEAD",
    "gh pr view 100",
    "herdr workspace list",
    "python3.14 -B -m pytest -q -p no:cacheprovider tests/test_garda_acceptare.py",
    "python3 -c \"import json; print(json.load(open('_graf/stare.json')))\"",
    "python3 -c \"import json; d = json.load(open('src/in.txt')); open('/tmp/o', 'w').write('x')\"",
    "ls src && cat src/in.txt",
]


@pytest.mark.parametrize("cmd", CAZURI_OBISNUITE, ids=[f"obisnuit_{i}" for i in range(len(CAZURI_OBISNUITE))])
def test_control_obisnuite_permise(tmp_path, cmd):
    r = rulare(tmp_path)
    assert decide_cmd(cmd, r) is None, cmd
