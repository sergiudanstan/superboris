"""Revizia PR #99/#100 (0.7.1): acceptare black-box pe decide() și tinte_comanda: interpretoare, cd/pushd, sed -I/-i SUFIX, chmod --reference."""
import importlib.util
import json
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)


@pytest.fixture(autouse=True)
def _sesiune_dispecer(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)


def rulare(tmp_path, status="ruleaza", final=None, analiza=True):
    sd = tmp_path / "_graf" / ("analiza" if analiza else "")
    sd.mkdir(parents=True)
    (sd / "stare.json").write_text(json.dumps({"noduri": {"an_decizie": {"status": status}}, "final": final}))
    (tmp_path / "src").mkdir(exist_ok=True)
    return tmp_path


# --- sed -I / chmod --reference ---

def refuzat_sed(r, cmd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is not None


@pytest.mark.parametrize("cmd", [
    "sed -I 's/x/y/' porti/f.py",
    "sed -I.bak 's/x/y/' porti/f.py",
    "sed -I '' 's/x/y/' porti/f.py",
    "sed -i .bak 's/x/y/' porti/f.py",
    "sed -I .orig 's/x/y/' porti/f.py",
    "sed -i '' -e 's/x/y/' porti/f.py",
    "chmod --reference ref.txt porti/f.py",
    "chmod --ref ref.txt porti/f.py",
    "chmod --reference=ref.txt porti/f.py",
    "chmod --ref ref.txt a.txt porti/f.py",
])
def test_sed_chmod_refuzat(tmp_path, cmd):
    assert refuzat_sed(rulare(tmp_path), cmd), cmd


@pytest.mark.parametrize("cmd", [
    "sed -i .bak 's/x/y/' ref.txt",              # sufixul și expresia nu sunt ținte
    "sed -I .orig 's/x/y/' alt.txt",
    "chmod --reference porti/ref.txt f.txt",      # F e citit, nu scris
    "chmod --ref porti/ref.txt f.txt",
    "chmod --reference=porti/ref.txt f.txt",
    "sed -I 's/x/y/' f.txt",
    "sed 's/x/y/' porti/f.py",                    # fără -i nu scrie
])
def test_sed_chmod_permis(tmp_path, cmd):
    # ținta reală (f.txt, ref.txt, alt.txt) cade în afara folderului de rulare
    afara = str(tmp_path.parent / "afara")
    for nume in ("ref.txt", "alt.txt", " f.txt"):
        cmd = cmd.replace(nume, f" {afara}/{nume.strip()}" if nume == " f.txt" else f"{afara}/{nume}")
    assert not refuzat_sed(rulare(tmp_path), cmd), cmd


def test_sed_chmod_tinte_exacte(tmp_path):
    assert garda.tinte_comanda(["sed", ["-i", ".bak", "s/x/y/", "f"]]) == ["f"]
    assert garda.tinte_comanda(["sed", ["-I", ".o", "-e", "s/x/y/", "f", "g"]]) == ["f", "g"]
    assert garda.tinte_comanda(["chmod", ["--reference", "R", "a", "b"]]) == ["a", "b"]
    assert garda.tinte_comanda(["chmod", ["--ref", "R", "a"]]) == ["a"]


# --- interpretoare, shell-uri imbricate, heredoc ---

def decide_i(tmp_path, cmd, cwd=None):
    r = rulare(tmp_path / "rul")
    cmd = cmd.replace("<RUL>", str(r))
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd or r)})


REFUZ_I = {
    "python_c_open_w": "python3 -c \"open('src/a.py','w').write('x')\"",
    "python_c_pathlib_write_text": "python3 -c \"import pathlib; pathlib.Path('src/b').write_text('x')\"",
    "python_heredoc_open_w": "python3 - <<'EOF'\nopen('src/a.py','w').write('x')\nEOF",
    "node_e_writeFileSync": "node -e \"require('fs').writeFileSync('src/a','x')\"",
    "perl_pi_e": "perl -pi -e 's/a/b/' src/a.py",
    "ruby_e_File_write": "ruby -e \"File.write('src/a','x')\"",
    "bash_c_cp": "bash -c 'cp /tmp/a src/a'",
    "sh_c_redirect": "sh -c \"echo x > src/a\"",
    "bash_heredoc_touch": "bash <<EOF\ntouch src/x\nEOF",
    "doua_linii_echo_apoi_cp": "echo ok\ncp /tmp/a src/a",
    "cat_redirect_heredoc": "cat > src/a <<EOF\nx\nEOF",
}


@pytest.mark.parametrize("cmd", REFUZ_I.values(), ids=REFUZ_I.keys())
def test_interp_refuz(tmp_path, cmd):
    motiv = decide_i(tmp_path, cmd)
    assert motiv and "an_decizie" in motiv, cmd


def test_interp_refuz_literal_absolut_cu_cwd_in_afara(tmp_path):
    r = rulare(tmp_path / "rul")
    motiv = garda.decide({"tool_name": "Bash", "cwd": "/tmp",
                          "tool_input": {"command": f"python3 -c \"open('{r}/src/a','w')\""}})
    assert motiv and "an_decizie" in motiv


PERMIS_I = {
    "python_c_citeste_open": "python3 -c \"print(open('src/a.py').read())\"",
    "python_c_json_load": "python3 -c \"import json; json.load(open('_graf/stare.json'))\"",
    "node_e_readFileSync": "node -e \"console.log(require('fs').readFileSync('src/a','utf8'))\"",
    "perl_ne_doar_citeste": "perl -ne 'print if /x/' src/a.py",
    "bash_c_cat": "bash -c 'cat src/a'",
    "heredoc_doar_citeste": "python3 - <<'EOF'\nprint(open('src/a.py').read())\nEOF",
    "python_script_fisier": "python3 script.py",
    "doua_linii_echo_ls": "echo ok\nls src",
}


@pytest.mark.parametrize("cmd", PERMIS_I.values(), ids=PERMIS_I.keys())
def test_interp_permis(tmp_path, cmd):
    assert decide_i(tmp_path, cmd) is None, cmd


def test_interp_permis_scriere_in_afara_cu_cwd_tmp(tmp_path):
    rulare(tmp_path / "rul")
    assert garda.decide({"tool_name": "Bash", "cwd": "/tmp",
                         "tool_input": {"command": "python3 -c \"open('/tmp/x','w').write('1')\""}}) is None


# --- cd/pushd, sed, chmod ---

def decide_c(cmd, cwd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)})


# (id, sablon cu {r}, cwd: "/tmp" sau "R", refuz?)
CAZURI_C = [
    # cd
    ("cd_and_touch_relativ_refuz", "cd {r} && touch src/a", "/tmp", True),
    ("cd_subdir_apoi_redirect_refuz", "cd {r}/src; echo x > a.py", "/tmp", True),
    ("pushd_and_cp_refuz", "pushd {r} && cp /tmp/a src/a", "/tmp", True),
    ("subshell_cd_touch_refuz", "(cd {r} && touch src/a)", "/tmp", True),
    ("subshell_cd_iese_din_paranteze_permis", "(cd {r}); touch /tmp/x", "/tmp", False),
    ("cd_tmp_touch_x_in_tmp_permis", "cd /tmp && touch x", "/tmp", False),
    ("cd_src_in_rulare_touch_refuz", "cd src && touch a.py", "R", True),
    ("cd_graf_liber_permis", "cd {r}/_graf && touch x", "R", False),
    # sed
    ("sed_I_gol_in_rulare_refuz", "sed -I '' 's/x/y/' src/a.py", "R", True),
    ("sed_i_bak_fisier_in_rulare_refuz", "sed -i .bak 's/x/y/' src/a.py", "R", True),
    ("sed_i_bak_fisier_in_tmp_permis", "sed -i .bak 's/x/y/' /tmp/a", "R", False),
    ("sed_I_orig_fisier_in_tmp_permis", "sed -I .orig 's/x/y/' /tmp/a", "R", False),
    # chmod --reference
    ("chmod_reference_valoare_in_rulare_tinta_tmp_permis", "chmod --reference src/r /tmp/a", "R", False),
    ("chmod_ref_valoare_in_rulare_tinta_tmp_permis", "chmod --ref src/r /tmp/a", "R", False),
    ("chmod_reference_tmp_tinta_in_rulare_refuz", "chmod --reference /tmp/r src/a", "R", True),
    ("chmod_ref_egal_tmp_tinta_in_rulare_refuz", "chmod --ref=/tmp/r src/a", "R", True),
    # regresii
    ("regresie_cp_target_egal_refuz", "cp --target=src /tmp/a", "R", True),
    ("regresie_sed_l_80_permis", "sed -l 80 -i 's/x/y/' /tmp/a", "R", False),
    ("regresie_chmod_x_refuz", "chmod -x src/a.sh", "R", True),
]


@pytest.mark.parametrize("sablon,cwdk,refuz", [c[1:] for c in CAZURI_C], ids=[c[0] for c in CAZURI_C])
def test_cd_sed_chmod(tmp_path, sablon, cwdk, refuz):
    r = rulare(tmp_path / 'rul')
    cwd = r if cwdk == "R" else cwdk
    motiv = decide_c(sablon.format(r=r), cwd)
    if refuz:
        assert motiv, f"asteptat REFUZ: {sablon}"
    else:
        assert motiv is None, f"asteptat PERMIS: {sablon} -> {motiv}"


# --- ținte pentru mutanți (revizia 0.7.1) ---
def test_subshell_cd_nu_scapa_in_cwd_ul_urmatoarei_comenzi(tmp_path):
    r = rulare(tmp_path / "rul")
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": f"(cd {r}); touch x"}, "cwd": "/tmp"}) is None


def test_here_string_la_capat_e_stdin_de_interpretor(tmp_path):
    r = rulare(tmp_path / "rul")
    cmd = "python3 <<< \"open('src/a.py','w')\""
    motiv = garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)})
    assert motiv and "an_decizie" in motiv


def test_shell_imbricat_pana_la_trei_nivele_refuzat(tmp_path):
    import shlex
    r = rulare(tmp_path / "rul")
    cmd = "touch src/a"
    for _ in range(3):
        cmd = "bash -c " + shlex.quote(cmd)
    motiv = garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)})
    assert motiv and "an_decizie" in motiv


def test_tinte_bash_peste_adancime_e_gol():   # 0.7.1 (revizia finală): limita e ADANCIME_BASH, nu 3
    n = garda.ADANCIME_BASH
    assert garda.tinte_bash("touch src/a", "/tmp", n + 1) == ["/tmp"]   # nu se analizează: scriere conservatoare în cwd
    assert garda.tinte_bash("touch src/a", "/tmp", n) == ["/tmp/src/a"]


# --- val 2: comenzi noi (curl/wget/tar/git/...) ---

def decis_v6(r, cmd, cwd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)}) is not None


# cwd = folderul rulării: ținta implicită (".") sau relativă cade în rulare
REFUZ_V6 = [
    "unlink porti/f.py", "install -d porti/nou", "install -d -m 755 porti/a porti/b", "install -dm755 porti/a",
    "install --directory porti/a", "install --dir porti/a",
    "mktemp porti/tmp.XXXX", "mktemp -d porti/d.XXXX", "mktemp -p porti", "mktemp -p . x.XXXX",
    "awk -i inplace '{print}' porti/f", "gawk -i inplace -v a=1 '{print}' porti/f", "awk -i inplace -f p.awk porti/f",
    "curl -o porti/f https://x/y", "curl --output porti/f https://x/y", "curl -sLo f https://x/y", "curl -O https://x/y",
    "curl --output-dir porti -O https://x/y",
    "wget https://x/y", "wget -O porti/f https://x/y", "wget -P porti https://x/y", "wget -qO f https://x/y",
    "tar xf a.tar", "tar -xzf a.tgz", "tar -xzf a.tgz -C porti", "tar --extract --directory=porti -f a.tar",
    "tar czf porti/a.tgz src", "tar -cf a.tar x", "tar --create --file=a.tar x",
    "unzip a.zip", "unzip a.zip -d porti", "unzip -o -d porti a.zip",
    "patch -p1 < x.patch", "patch -p1 -d porti -i x.patch", "patch porti/f x.patch",
    "git checkout main", "git switch main", "git restore f", "git reset --hard", "git reset --hard HEAD~1", "git clean -fd",
    "git stash", "git stash pop", "git apply x.patch", "git pull", "git merge x", "git rebase main", "git rm f",
    "git cherry-pick abc", "git revert abc", "git mv a b", "git init", "git clone https://x/r", "git -C porti checkout .",
    "git am x.mbox", "git -c core.x=1 checkout x",
]


@pytest.mark.parametrize("cmd", REFUZ_V6)
def test_v6_refuzat(tmp_path, cmd):
    r = rulare(tmp_path / 'rul')
    assert decis_v6(r, cmd, r), cmd


# cwd = alt folder, fără cale în rulare; sau citiri care nu scriu nimic
AFARA_V6 = [
    "unlink f", "install -d d", "mktemp", "mktemp -d", "mktemp -t pre", "curl -o f https://x/y", "curl -O https://x/y",
    "wget https://x/y", "tar xf a.tar", "unzip a.zip", "patch -p1 < x.patch", "git checkout main", "git init", "git clone u",
    "awk -i inplace '{print}' f", "git -C d reset --hard",
]
CITIRI_V6 = [
    "curl https://x/y", "curl -o /dev/null https://x/y", "curl -sS -H 'A: b' https://x/y", "wget -O - https://x/y",
    "wget -O- https://x/y", "tar tf a.tar", "tar -tzf a.tgz", "unzip -l a.zip", "unzip -t a.zip", "unzip -p a.zip f",
    "tar -xOf a.tar f", "awk '{print}' f", "awk -f p.awk f", "mktemp", "mktemp -d", "mktemp -t pre",
    "git status", "git diff", "git log", "git show", "git fetch", "git branch", "git branch -a", "git rev-parse HEAD",
    "git ls-files", "git remote -v", "git config --get x", "git stash list", "git stash show", "git reset",
    "git reset HEAD~1", "git clean -n", "git apply --check x.patch", "git -C /tmp/afara status", "git add f", "git commit -m x",
    "git switch -c nou", "git checkout -b nou", "git reset -- f", "git branch -D x",
]


@pytest.mark.parametrize("cmd", AFARA_V6)
def test_v6_afara_permis(tmp_path, cmd):
    r = rulare(tmp_path / 'rul')
    assert not decis_v6(r, cmd, tmp_path.parent / "afara"), cmd


@pytest.mark.parametrize("cmd", CITIRI_V6)
def test_v6_citiri_permise(tmp_path, cmd):
    r = rulare(tmp_path / 'rul')
    assert not decis_v6(r, cmd, r), cmd


def test_v6_tinte_exacte():
    t = garda.tinte_comanda
    assert t(["mktemp", ["-p", "D", "x.XXXX"]]) == ["D/x.XXXX"]
    assert t(["mktemp", ["-d"]]) == []
    assert t(["awk", ["-i", "inplace", "{p}", "f", "g"]]) == ["f", "g"]
    assert t(["awk", ["-i", "inplace", "-f", "p.awk", "f"]]) == ["f"]
    assert t(["curl", ["-o", "F", "u"]]) == ["F"]
    assert t(["curl", ["-O", "u"]]) == ["."]
    assert t(["curl", ["--output-dir", "D", "-O", "u"]]) == ["D"]
    assert t(["wget", ["-O", "-", "u"]]) == []
    assert t(["wget", ["-P", "D", "u"]]) == ["D"]
    assert t(["tar", ["xf", "a.tar"]]) == ["."]
    assert t(["tar", ["-xzf", "a", "-C", "D"]]) == ["D"]
    assert t(["tar", ["czf", "a.tgz", "src"]]) == ["a.tgz"]
    assert t(["tar", ["xf", "a.tar", "-C", "D"]]) == ["D"]
    assert t(["unzip", ["a.zip", "-d", "D"]]) == ["D"]
    assert t(["patch", ["f", "x.patch"]]) == ["f"]
    assert t(["patch", ["-p1", "-d", "D"]]) == ["D"]
    assert t(["git", ["-C", "D", "checkout", "x"]]) == ["D/."]
    assert t(["git", ["clone", "u", "dir"]]) == ["dir"]
    assert t(["git", ["-C", "A", "-C", "B", "init"]]) == ["A/B/."]
    assert t(["install", ["-d", "a", "b"]]) == ["a", "b"]


# tura 3: worktree, submodule, patch -o, tar fără -f
REFUZ3_V6 = [
    "git worktree add porti/wt", "git worktree add -b br porti/wt main", "git worktree remove porti/wt", "git worktree prune",
    "git worktree move porti/a porti/b", "git submodule update", "git submodule update --init --depth 1 porti/m",
    "git submodule add https://x/m porti/m", "git submodule init", "git submodule foreach 'git pull'", "git submodule sync",
    "git submodule deinit -f porti/m", "patch -o porti/out f x.patch", "patch --output=porti/out f x.patch",
    "tar x < a.tar", "tar -x -C porti < a.tar",
]
PERMIS3_V6 = [
    "git worktree list", "git worktree add -b br $HOME/afara/wt main", "git submodule status", "git add f", "git commit -m x",
    "patch -o /tmp/afara/out porti/f x.patch",     # scrie doar OUT; porti/f e doar citit
    "tar c src", "tar cf - src", "tar -c src > /tmp/afara/a.tar",
]


@pytest.mark.parametrize("cmd", REFUZ3_V6)
def test_v6_refuzat_3(tmp_path, cmd):
    r = rulare(tmp_path / 'rul')
    assert decis_v6(r, cmd, r), cmd


@pytest.mark.parametrize("cmd", PERMIS3_V6)
def test_v6_permis_3(tmp_path, cmd):
    r = rulare(tmp_path / 'rul')
    assert not decis_v6(r, cmd, tmp_path.parent / "afara"), cmd


def test_v6_tinte_exacte_3():
    t = garda.tinte_comanda
    assert t(["git", ["worktree", "add", "-b", "br", "P", "ref"]]) == ["P"]
    assert t(["git", ["worktree", "move", "A", "B"]]) == ["A", "B"]
    assert t(["git", ["worktree", "list"]]) == []
    assert t(["git", ["submodule", "add", "-b", "x", "U", "P"]]) == ["P"]
    assert t(["git", ["submodule", "update", "--depth", "1"]]) == ["."]
    assert t(["patch", ["-o", "OUT", "f", "p"]]) == ["OUT"]
    assert t(["patch", ["--output=OUT", "f"]]) == ["OUT"]
    assert t(["tar", ["x"]]) == ["."]
    assert t(["tar", ["c", "src"]]) == []


# --- val 2: interpretoare citire/scriere, compuse shell ---

def decide_v7(tmp_path, cmd):
    r = rulare(tmp_path / "rul")
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)})


PERMIS_V7 = {
    "json_load_apoi_scrie_tmp": "python3 -c \"import json; d=json.load(open('stare.json')); open('/tmp/zz/o.json','w').write('x')\"",
    "shutil_copy_din_rulare_in_tmp": "python3 -c \"import shutil; shutil.copy('graf.py','/tmp/g.py')\"",
    "subprocess_run_python_graf": "python3 -c \"import subprocess; subprocess.run(['python3','graf.py','reguli'])\"",
    "os_system_ls": "python3 -c \"import os; os.system('ls graf.py')\"",
    "print_graf_py_import_subprocess": "python3 -c \"print('graf.py'); import subprocess\"",
    "pandas_read_csv_to_csv_tmp": "python3 -c \"import pandas as pd; df=pd.read_csv('graf.py'); df.to_csv('/tmp/x.csv')\"",
    "heredoc_citeste_src_scrie_tmp": "python3 - <<'EOF'\nd=open('src/a.py').read()\nopen('/tmp/o.txt','w').write(d)\nEOF",
    "node_citeste_src_scrie_tmp": "node -e \"const fs=require('fs'); fs.writeFileSync('/tmp/o', fs.readFileSync('src/a.js'))\"",
}


@pytest.mark.parametrize("cmd", PERMIS_V7.values(), ids=PERMIS_V7.keys())
def test_v7_permis(tmp_path, cmd):
    assert decide_v7(tmp_path, cmd) is None, cmd


REFUZ_V7 = {
    "subprocess_run_cp": "python3 -c \"import subprocess; subprocess.run(['cp','/tmp/a','src/a'])\"",
    "os_system_touch": "python3 -c \"import os; os.system('touch src/x')\"",
    "shutil_copy_in_src": "python3 -c \"import shutil; shutil.copy('/tmp/a','src/b.py')\"",
    "os_rename_sursa_iese": "python3 -c \"import os; os.rename('src/a.py','/tmp/a.py')\"",
    "tinta_din_variabila": "python3 -c \"p='src/a.py'; open(p,'w').write('x')\"",
    "node_execSync_rm": "node -e \"require('child_process').execSync('rm src/a')\"",
    "ruby_FileUtils_rm": "ruby -e \"FileUtils.rm('src/a')\"",
    "perl_unlink": "perl -e 'unlink \"src/a\"'",
    "cd_src_apoi_python_open_o": "cd src && python3 -c \"open('o','w')\"",
    "if_then_touch": "if true; then touch src/o; fi",
    "for_do_touch": "for i in 1 2; do touch src/$i; done",
    "acolade_rm": "[ -f x ] && { rm src/f; }",
    "while_do_cp": "while false; do cp /tmp/a src/a; done",
    "negare_touch": "! touch src/o",
    "case_touch": "case x in x) touch src/o;; esac",
}


@pytest.mark.parametrize("cmd", REFUZ_V7.values(), ids=REFUZ_V7.keys())
def test_v7_refuz(tmp_path, cmd):
    motiv = decide_v7(tmp_path, cmd)
    assert motiv and "an_decizie" in motiv, cmd


# --- val 2: comenzi imbricate (find/xargs/eval/timeout) ---

def decide_v8(cmd, cwd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)})


REFUZ_V8 = ['unlink src/a', 'install -d src/d', 'mktemp src/tmp.XXXX', "awk -i inplace '{print}' src/a", 'curl -o src/a https://x', 'curl -O https://x/a', 'wget https://x/a', 'wget -O src/a https://x', 'tar xf /tmp/a.tar', 'tar -xzf /tmp/a.tgz -C src', 'unzip /tmp/a.zip', 'patch -p1 < /tmp/x.patch', 'git checkout -- src/a', 'git reset --hard', 'git clean -fd', 'git stash', 'git apply /tmp/x.patch', 'git pull', 'find src -delete', "find . -name '*.pyc' -exec rm {} +", 'ls | xargs rm', "eval 'touch src/o'", 'timeout 5 cp /tmp/a src/a']
PERMIS_V8 = ['curl -o /tmp/a https://x', 'curl -s https://x', 'wget -O /tmp/a https://x', 'wget -O - https://x', 'tar tf /tmp/a.tar', 'tar -xf /tmp/a.tar -C /tmp/d', 'unzip -l /tmp/a.zip', 'unzip /tmp/a.zip -d /tmp/d', 'git status', 'git diff', 'git log -3', 'git fetch', 'git -C /tmp/r checkout -- a', "find src -name '*.py'", 'find src -exec cat {} \\;', 'ls | xargs cat', "eval 'cat src/a'", 'timeout 5 cat src/a', 'mktemp', "awk '{print}' src/a"]


def _id_V8(c):
    return "".join(ch if ch.isalnum() else "_" for ch in c).strip("_")


@pytest.mark.parametrize("cmd", REFUZ_V8, ids=[_id_V8(c) for c in REFUZ_V8])
def test_v8_refuz(tmp_path, cmd):
    assert decide_v8(cmd, rulare(tmp_path / 'rul')), f"asteptat REFUZ_V8: {cmd}"


@pytest.mark.parametrize("cmd", PERMIS_V8, ids=[_id_V8(c) for c in PERMIS_V8])
def test_v8_permis(tmp_path, cmd):
    motiv = decide_v8(cmd, rulare(tmp_path / 'rul'))
    assert motiv is None, f"asteptat PERMIS_V8: {cmd}"


def test_cp_prefix_scurt_de_optiune_lunga_refuzat(tmp_path):
    r = rulare(tmp_path / "rul")
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": "cp --t src /tmp/a"}, "cwd": str(r)})


# --- val 3: substituții, plafon, literali atribuiți unei variabile (cwd = rularea) ---
REFUZ_S = ['git commit -m "$(touch o)"', "echo `touch o`", "python3 -c \"p='o'; open(p,'w')\""]
PERMIS_S = ["echo '$(touch o)'", 'git commit -m "$(cat <<\'EOF\'\nmesaj\nEOF\n)"', 'echo "$(date)"']


@pytest.mark.parametrize("cmd", REFUZ_S, ids=["git_commit_subst", "backticks", "variabila_literal"])
def test_v3_refuz(tmp_path, cmd):
    r = rulare(tmp_path / "rul")
    motiv = garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)})
    assert motiv and "an_decizie" in motiv, cmd


@pytest.mark.parametrize("cmd", PERMIS_S, ids=["ghilimele_simple", "heredoc_in_subst", "date"])
def test_v3_permis(tmp_path, cmd):
    r = rulare(tmp_path / "rul")
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None


def test_v3_plafon_250k_e_scriere_in_cwd(tmp_path):
    """0.7.1 (revizia finală): o comandă peste plafon nu se analizează și contează ca scriere în cwd: refuz doar în rulare."""
    r = rulare(tmp_path / "rul")
    mare = "echo " + "a" * 250_000
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": mare}, "cwd": str(r)})
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": mare}, "cwd": "/tmp"}) is None


def test_dupa_redirectie_urmatoarele_comenzi_sunt_analizate(tmp_path):
    r = rulare(tmp_path / "rul")
    cmd = "echo x > /tmp/f; touch src/o"
    motiv = garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)})
    assert motiv and "an_decizie" in motiv


def test_substitutie_la_ultima_adancime_inca_analizata():   # 0.7.1 (revizia finală): limita e ADANCIME_BASH
    n = garda.ADANCIME_BASH
    assert garda.tinte_bash('echo "$(touch src/a)"', "/tmp", n - 1) == ["/tmp/src/a"]   # în ghilimele: doar recursia o vede
    assert garda.tinte_bash('echo "$(touch src/a)"', "/tmp", n) == ["/tmp"]   # recursia prea adâncă: cwd-ul
