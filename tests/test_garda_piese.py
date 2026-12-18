"""Revizia PR #99/#100 (0.7.2): teste pe piesele gărzii dispecerului (preproceseaza, tokeni, interpretoare, scrie_cod, literali)."""
import importlib.util
import shlex
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)

p = garda.preproceseaza
tokeni = garda.tokeni
e_interpretor = garda.e_interpretor
ci = garda.cod_interpretor
scrie_cod = garda.scrie_cod
L = garda.literali



# --- preproceseaza (heredoc, continuări) ---

def test_python_stdin():
    assert p("python3 - <<'EOF'\nprint(1)\nopen('x','w')\nEOF\n") == (
        "python3 - <<'EOF'\n", ["print(1)\nopen('x','w')"])


def test_cat_redirect():
    assert p("cat > f <<EOF\nhello\nEOF") == ("cat > f <<EOF\n", ["hello"])


def test_doua_pe_linie():
    c, b = p("cat <<A; cat <<B\nuna\nA\ndoua\nB\necho gata")
    assert c == "cat <<A; cat <<B\necho gata"
    assert b == ["una", "doua"]


def test_dash_tab():
    c, b = p("cat <<-EOF\n\tx\n\t\tEOF\nls")
    assert c == "cat <<-EOF\nls" and b == ["\tx"]


def test_dash_tab_nu_taie_fara_dash():
    c, b = p("cat <<EOF\nx\n\tEOF\nEOF\nls")
    assert b == ["x\n\tEOF"] and c == "cat <<EOF\nls"


def test_here_string():
    cmd = "cat <<< word\nls"
    assert p(cmd) == (cmd, [])


def test_in_ghilimele_duble():
    cmd = 'echo "a<<b"\nls'
    assert p(cmd) == (cmd, [])


def test_in_ghilimele_simple():
    cmd = "echo 'a<<EOF'\nrm x"
    assert p(cmd) == (cmd, [])


def test_neterminat():
    assert p("cat <<EOF\na\nb") == ("cat <<EOF\n", ["a\nb"])


def test_continuare():
    assert p("echo a \\\nb") == ("echo a  b", [])


def test_continuare_in_ghilimele_simple_pastrata():
    cmd = "echo 'a\\\nb'"
    assert p(cmd) == (cmd, [])


def test_fara_heredoc():
    cmd = "ls -la; echo hi | wc"
    assert p(cmd) == (cmd, [])


def test_spatiu_si_ghilimele_dubla():
    c, b = p('cat << "END"\n$x\nEND\n')
    assert c == 'cat << "END"\n' and b == ["$x"]


def test_continuare_in_corp_pastrata():
    c, b = p("cat <<EOF\na \\\nb\nEOF")
    assert b == ["a \\\nb"]


def test_corp_gol():
    assert p("cat <<EOF\nEOF\n") == ("cat <<EOF\n", [""])


def test_comentariu():
    cmd = "ls # <<EOF\nrm x"
    assert p(cmd) == (cmd, [])


# --- tokeni ---

def vechi(cmd):
    try:
        lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()<>")
        lx.whitespace_split = True
        return list(lx)
    except ValueError:
        return []


UNA = ["echo hi", "cp a b", "cd x && cp a b", "a | b |& c", "a || b; c & d", "(cd x; ls) > f", "echo a >> f 2>&1",
       "cat < in > out", "a >| f", "a &> f", "cat <<< word", "cat <<EOF", "sed -i s/a/b/ f", "echo 'a;b' \"c|d\" > f",
       "cat <(ls) x", "echo $(ls) y", "FOO=1 cp a b", "x \\; y", "ls;", "(a)"]


@pytest.mark.parametrize("c", UNA)
def test_ca_vechiul(c):
    assert tokeni(c) == vechi(c)


def test_doua_linii():
    assert tokeni("echo a\ncp x src/b") == ["echo", "a", ";", "cp", "x", "src/b"]


def test_trei_linii():
    assert tokeni("a\nb\nc") == ["a", ";", "b", ";", "c"]


def test_and_la_capat():
    assert tokeni("a &&\nb") == ["a", "&&", ";", "b"]


def test_sau_si_pipe_la_capat():
    assert tokeni("a ||\nb") == ["a", "||", ";", "b"]
    assert tokeni("a |\nb") == ["a", "|", ";", "b"]


def test_punct_virgula_newline():
    t = tokeni("a;\nb")
    assert t[0] == "a" and t[-1] == "b" and set(t[1:-1]) == {";"} and t[1:-1]


def test_paranteza_newline():
    assert tokeni("(cd x)\ncp a b") == ["(", "cd", "x", ")", ";", "cp", "a", "b"]


def test_paranteze_lipite():
    assert tokeni("((a))") == ["(", "(", "a", ")", ")"]
    assert tokeni("(a);(b)") == ["(", "a", ")", ";", "(", "b", ")"]


def test_redirectii_raman():
    assert tokeni("a > f\nb >> g") == ["a", ">", "f", ";", "b", ">>", "g"]
    assert tokeni("a 2>&1\nb") == ["a", "2", ">&", "1", ";", "b"]


def test_comentariu():
    assert tokeni("a # cp x y\nb") == ["a", ";", "b"]
    assert tokeni("# doar\ncp a b") == ["cp", "a", "b"] or tokeni("# doar\ncp a b") == [";", "cp", "a", "b"]


def test_diez_in_cuvant_sau_ghilimele():
    assert tokeni("echo a#b") == ["echo", "a#b"]
    assert tokeni("echo '# x' \"# y\" > f") == ["echo", "# x", "# y", ">", "f"]
    assert tokeni("echo ${#x}") == ["echo", "${#x}"]  # vechiul trunchia la `#`


def test_ghilimele_cu_newline():
    assert tokeni('echo "a\nb" > f') == ["echo", "a\nb", ">", "f"]
    assert tokeni("echo 'a\nb'\ncp x y") == ["echo", "a\nb", ";", "cp", "x", "y"]


def test_ghilimele_neinchise():   # 0.7.2: None = comanda nu se poate citi (garda o tratează conservator)
    assert tokeni('echo "abc\ncp x y') is None
    assert tokeni("echo 'a") is None


def test_linie_goala_si_final():
    assert tokeni("") == []
    assert tokeni("a\n") == ["a", ";"]


# --- interpretoare ---

@pytest.mark.parametrize("n,f", [
    ("bash", "shell"), ("sh", "shell"), ("zsh", "shell"), ("dash", "shell"), ("/bin/bash", "shell"),
    ("python", "python"), ("python3", "python"), ("python3.14", "python"), ("/usr/bin/python3", "python"),
    ("node", "node"), ("ruby", "ruby"), ("perl", "perl"), ("/usr/bin/perl", "perl"),
    ("cat", None), ("python-config", None), ("bashful", None), ("", None), ("shred", None),
])
def test_familie(n, f):
    assert e_interpretor(n) == f


def r(fam, cod, arg=(), loc=False):
    return {"familie": fam, "cod": cod, "argumente": list(arg), "pe_loc": loc}


def test_python_c():
    assert ci("python3", ["-c", "print(1)"], None) == r("python", "print(1)")


def test_python_c_args():
    assert ci("python3", ["-c", "x", "a", "b"], None) == r("python", "x", ["a", "b"])


@pytest.mark.parametrize("a", [["-Bc", "X"], ["-uc", "X"], ["-cX"], ["-B", "-c", "X"], ["-W", "ignore", "-c", "X"],
                               ["-X", "dev", "-uc", "X"]])
def test_python_grupuri(a):
    assert ci("python3.14", a, None) == r("python", "X")


def test_python_stdin():
    assert ci("python3", ["-"], "open('f','w')") == r("python", "open('f','w')")
    assert ci("python3", [], "code") == r("python", "code")
    assert ci("python3", ["-u", "-", "a"], "code") == r("python", "code", ["a"])


def test_python_none():
    assert ci("python3", ["-m", "http.server"], None) is None
    assert ci("python3", ["-m", "pytest"], "x") is None
    assert ci("python3", ["script.py"], "x") is None
    assert ci("python3", [], None) is None
    assert ci("python3", ["-c"], None) is None


def test_node():
    assert ci("node", ["-e", "fs.x()"], None) == r("node", "fs.x()")
    assert ci("node", ["--eval", "A"], None) == r("node", "A")
    assert ci("node", ["-p", "1+1"], None) == r("node", "1+1")
    assert ci("node", ["--print=1"], None) == r("node", "1")
    assert ci("node", ["-pe", "1"], None) == r("node", "1")
    assert ci("node", ["-e", "A", "x"], None) == r("node", "A", ["x"])
    assert ci("node", [], "stdincode") == r("node", "stdincode")
    assert ci("node", ["app.js"], "x") is None


def test_ruby():
    assert ci("ruby", ["-e", "File.write(1)"], None) == r("ruby", "File.write(1)")
    assert ci("ruby", ["-e", "a", "-e", "b"], None) == r("ruby", "a\nb")
    assert ci("ruby", [], "sc") == r("ruby", "sc")
    assert ci("ruby", ["x.rb"], None) is None


def test_perl_e():
    assert ci("perl", ["-e", "print 1"], None) == r("perl", "print 1")
    assert ci("perl", ["-E", "say 1"], None) == r("perl", "say 1")
    assert ci("perl", ["-pe", "s/a/b/", "f"], None) == r("perl", "s/a/b/", ["f"])
    assert ci("perl", ["-lne", "print", "f", "g"], None) == r("perl", "print", ["f", "g"])


def test_perl_inplace():
    assert ci("perl", ["-pi", "-e", "s/a/b/", "f"], None) == r("perl", "s/a/b/", ["f"], True)
    assert ci("perl", ["-i.bak", "-pe", "s/a/b/", "f"], None) == r("perl", "s/a/b/", ["f"], True)
    assert ci("perl", ["-i", "-ne", "print", "f"], None) == r("perl", "print", ["f"], True)
    assert ci("perl", ["-p", "-i", "-e", "x", "a", "b"], None) == r("perl", "x", ["a", "b"], True)


def test_perl_pie_fara_cod():
    # -pie: `e` e sufixul lui -i; "x" e script
    assert ci("perl", ["-pie", "x", "f"], None) is None


def test_perl_stdin():
    assert ci("perl", [], "print 1") == r("perl", "print 1")
    assert ci("perl", ["-i"], "print 1") == r("perl", "print 1", [], True)
    assert ci("perl", ["s.pl"], "x") is None


def test_shell_c():
    assert ci("bash", ["-c", "echo hi > f"], None) == r("shell", "echo hi > f")
    assert ci("sh", ["-c", "x", "a0", "a1"], None) == r("shell", "x", ["a0", "a1"])
    for g in ("-lc", "-ec", "-xc", "-exc"):
        assert ci("zsh", [g, "X"], None) == r("shell", "X")
    assert ci("bash", ["--norc", "-c", "X"], None) == r("shell", "X")
    assert ci("bash", ["-o", "pipefail", "-c", "X"], None) == r("shell", "X")


def test_shell_stdin_script():
    assert ci("bash", [], "rm f") == r("shell", "rm f")
    assert ci("bash", ["-s"], "rm f") == r("shell", "rm f")
    assert ci("sh", ["-"], "rm f") == r("shell", "rm f")
    assert ci("bash", ["script.sh"], "x") is None
    assert ci("bash", ["script.sh"], None) is None
    assert ci("bash", ["-c"], None) is None


def test_nu_interpretor():
    assert ci("cat", ["-c", "x"], None) is None


# --- scrie_cod ---

POZ = [
    ("python", "open(p,'w').write('x')"),
    ("python", 'open(p, "a").write(s)'),
    ("python", "open(p, mode='wb').write(b)"),
    ("python", "open(p,'r+').write('x')"),
    ("python", "open(p, 'x')"),
    ("python", "m='w'\nopen(p, m)"),
    ("python", "from pathlib import Path; Path(p).write_text('x')"),
    ("python", "Path(p).write_bytes(b'x')"),
    ("python", "Path(p).open('w')"),
    ("python", "Path(d).mkdir(parents=True)"),
    ("python", "Path(p).touch()"),
    ("python", "Path(p).unlink()"),
    ("python", "Path(a).rename(b)"),
    ("python", "Path(a).replace(b)"),
    ("python", "import os; os.remove(p)"),
    ("python", "import os; os.unlink(p)"),
    ("python", "os.rename(a, b)"),
    ("python", "os.replace(a, b)"),
    ("python", "os.makedirs(d, exist_ok=True)"),
    ("python", "os.mkdir(d)"),
    ("python", "os.rmdir(d)"),
    ("python", "import shutil; shutil.copy(a, b)"),
    ("python", "shutil.rmtree(d)"),
    ("python", "import json; json.dump(x, open(p,'w'))"),
    ("python", "import subprocess; subprocess.run(['ls'])"),
    ("python", "from subprocess import check_output\ncheck_output('ls')"),
    ("python", "import os; os.system('ls')"),
    ("python", "os.open(p, os.O_WRONLY | os.O_CREAT)"),
    ("python", "df.to_csv('out.csv')"),
    ("python", "print('x')\nwith open(p, 'w') as f:\n    f.write('a')"),
    ("node", "require('fs').writeFileSync(p, 'x')"),
    ("node", "fs.appendFileSync(p, s)"),
    ("node", "fs.appendFile(p, s, cb)"),
    ("node", "fs.mkdirSync(d, {recursive:true})"),
    ("node", "fs.rmSync(d, {recursive:true})"),
    ("node", "fs.unlinkSync(p)"),
    ("node", "fs.renameSync(a, b)"),
    ("node", "fs.copyFileSync(a, b)"),
    ("node", "fs.createWriteStream(p).write('x')"),
    ("node", "await fs.promises.writeFile(p, 'x')"),
    ("node", "const cp = require('child_process'); cp.execSync('ls')"),
    ("node", "import('node:child_process').then(m => m.exec('ls'))"),
    ("node", "fs.openSync(p, 'w')"),
    ("ruby", "File.write(p, 'x')"),
    ("ruby", "File.open(p, 'w') { |f| f << 'x' }"),
    ("ruby", "File.open p, 'a' do |f| f.puts 1 end"),
    ("ruby", "File.open(p, mode: 'w')"),
    ("ruby", "require 'fileutils'; FileUtils.mkdir_p(d)"),
    ("ruby", "FileUtils.rm_rf(d)"),
    ("ruby", "system('ls')"),
    ("ruby", "system 'ls -l'"),
    ("ruby", "x = `ls`"),
    ("ruby", "File.delete(p)"),
    ("ruby", "puts 1; %x(ls)"),
    ("perl", "open(my $f, '>', $p) or die; print $f 'x';"),
    ("perl", 'open(F, ">f"); print F "x";'),
    ("perl", 'open F, ">>f"; print F "x";'),
    ("perl", "open(my $f, '>>', $p)"),
    ("perl", "open(my $f, '+<', $p)"),
    ("perl", "unlink $p"),
    ("perl", "unlink($p)"),
    ("perl", "rename($a, $b)"),
    ("perl", "mkdir $d"),
    ("perl", "system('ls')"),
    ("perl", "my $o = `ls`;"),
    ("perl", "my $o = qx(ls);"),
    ("perl", 'open(P, "ls |")'),
]

NEG = [
    ("python", "print(open(p).read())"),
    ("python", "open(p, 'r').read()"),
    ("python", "open(p, 'rb').read()"),
    ("python", "open(p, encoding='utf-8').read()"),
    ("python", "open(p, mode='r', encoding='utf-8').read()"),
    ("python", "import json; print(json.load(open(p)))"),
    ("python", "from pathlib import Path; print(Path(p).read_text())"),
    ("python", "print('write')"),
    ("python", "print('os.remove(x) and open(p, \"w\")')"),
    ("python", "import os; print(os.path.exists(p))"),
    ("python", "import os; print(os.listdir('.'))"),
    ("python", "import glob; print(glob.glob('*.py'))"),
    ("python", "print('abc'.replace('a', 'b'))"),
    ("python", "# os.remove(x)\nprint(1)"),
    ("python", "import sys; sys.stdout.write('x')"),
    ("python", "df = df.rename(columns={'a': 'b'})"),
    ("python", "import shutil; print(shutil.which('ls'))"),
    ("python", "s = '''subprocess.run(x)'''; print(len(s))"),
    ("node", "console.log(require('fs').readFileSync(p, 'utf8'))"),
    ("node", "console.log('fs.writeFileSync(p)')"),
    ("node", "console.log(fs.readdirSync('.'))"),
    ("node", "console.log(fs.existsSync(p))"),
    ("node", "process.stdout.write('x')"),
    ("node", "const m = /a(b)/.exec(s); console.log(m)"),
    ("node", "// fs.rmSync(d)\nconsole.log(1)"),
    ("node", "fs.openSync(p, 'r')"),
    ("node", "console.log(JSON.parse(fs.readFileSync(p)))"),
    ("ruby", "puts File.read(p)"),
    ("ruby", "File.open(p, 'r') { |f| puts f.read }"),
    ("ruby", "File.open(p) { |f| puts f.read }"),
    ("ruby", "puts 'system write'"),
    ("ruby", "puts File.exist?(p)"),
    ("ruby", "puts Dir.glob('*').inspect"),
    ("ruby", "# system('ls')\nputs 1"),
    ("ruby", "h = {system: 1}; puts h"),
    ("perl", "open(my $f, '<', $p) or die; while (<$f>) { print }"),
    ("perl", 'print "write unlink\\n";'),
    ("perl", 'open(F, "<f"); print <F>;'),
    ("perl", 'open(F, $p); print <F>;'),
    ("perl", "my %h = (link => 1); print $h{link};"),
    ("perl", "open(my $f, '<:encoding(UTF-8)', $p); print <$f>;"),
    ("perl", "# system('ls')\nprint 1;"),
]


@pytest.mark.parametrize("fam,cod", POZ)
def test_pozitiv(fam, cod):
    assert scrie_cod(cod, fam) is True


@pytest.mark.parametrize("fam,cod", NEG)
def test_negativ(fam, cod):
    assert scrie_cod(cod, fam) is False


def test_numere():
    assert len(POZ) >= 25 and len(NEG) >= 20


def test_familie_necunoscuta():
    assert scrie_cod("x", "cobol") is True


# --- literali ---

@pytest.mark.parametrize("cod,asteptat", [
    ("open('a.txt')", ["a.txt"]),
    ('open("b.txt")', ["b.txt"]),
    (r"open('it\'s.txt')", ["it's.txt"]),
    (r'open("a\"b")', ['a"b']),
    (r"open('a\\b')", ["a\\b"]),
    ("open(r'C:\\x\\y')", ["C:\\x\\y"]),
    ("open(b'p.bin')", ["p.bin"]),
    ("open(rb'p.bin')", ["p.bin"]),
    ("open(BR'p.bin')", ["p.bin"]),
    ("open(R'p')", ["p"]),
    ("x='''abc.txt'''", ["abc.txt"]),
    ('x="""abc.txt"""', ["abc.txt"]),
    ("x='''a\nb'''", []),
    ("x=`/tmp/f.txt`", ["/tmp/f.txt"]),
    ("x=`/tmp/${d}/f.txt`", []),
    ('f"{d}/out.txt"', ["/out.txt"]),
    ('f"a{x}b"', ["ab"]),
    ('f"{{lit}}.txt"', ["{lit}.txt"]),
    ("open(f'{a[\"k\"]}/z')", ["/z"]),
    ("open('f','w')", ["f"]),
    ("open('f','wb'); open('g','a'); open('h','r+')", ["f", "g", "h"]),
    ("open('f', encoding='utf-8')", ["f"]),
    ("x='%s'; y='{}'; z='f.txt'", ["f.txt"]),
    ("x=''; y=\"\"", []),
    ("x='a\\nb'", []),
    ("x='" + "a" * 301 + "'", []),
    ("x='" + "a" * 300 + "'", ["a" * 300]),
    ("# 'no.txt'\nopen('si.txt')", ["si.txt"]),
    ("// 'no.txt'\nopen('si.txt')", ["si.txt"]),
    ("open('a#b.txt')", ["a#b.txt"]),
    ("open('http://x//y')", ["http://x//y"]),
    ("open('p'); open('q'); open('p')", ["p", "q"]),
    ("a('z.txt'); b('y.txt'); c('x.txt')", ["z.txt", "y.txt", "x.txt"]),
    ("x = 'pp' # 'b'", ["pp"]),
    ("x = 'abc", []),
    ("open('>>')", []),
    ("open('UTF-8')", []),
])
def test_cazuri(cod, asteptat):
    assert L(cod) == asteptat


# --- ținte pentru mutanți (revizia 0.7.2) ---
def test_preproceseaza_diez_la_inceput_e_comentariu():
    cmd = "# <<EOF\nrm x"
    assert p(cmd) == (cmd, [])


def test_preproceseaza_heredoc_la_capat_fara_eticheta():
    assert p("cat <<") == ("cat <<", [])
    assert p("cat << ") == ("cat << ", [])


def test_tokeni_backslash_la_capat():
    assert tokeni("a \\") is None


def test_tokeni_comentariu_lungime_impara():
    assert tokeni("a # abc\nb") == ["a", ";", "b"]
    assert tokeni("a # ab\nb") == ["a", ";", "b"]


def test_dupa_dublu_minus_argumentele():
    assert ci("python3", ["-c", "X", "--", "a"], None) == r("python", "X", ["a"])
    assert ci("perl", ["-e", "x", "--", "f"], None) == r("perl", "x", ["f"])


def test_shell_argument_gol_si_flag_fara_c_inainte_de_c():
    assert ci("bash", ["", "x"], None) is None
    assert ci("bash", ["-x", "-c", "X"], None) == r("shell", "X")
    assert ci("sh", ["-e", "-c", "X", "a0"], None) == r("shell", "X", ["a0"])


def test_diez_dupa_dolar_comentariu_doar_la_perl():
    assert scrie_cod("a=1;$# os.remove(p)\nprint(1)", "python") is False
    assert scrie_cod("my $n = $#a; unlink($p)", "perl") is True


def test_comentariu_bloc_doar_la_node():
    assert scrie_cod("/* fs.rmSync(d) */ console.log(1)", "node") is False
    assert scrie_cod("a = 1 /* os.remove(p) */", "python") is True


def test_triplu_ghilimele_cu_escape_si_lungime_impara():
    assert scrie_cod("x='''abc'''; os.remove(p)", "python") is True
    assert scrie_cod("x='''a\\x'''; os.remove(p)", "python") is True


def test_paranteza_in_literal_nu_strica_argumentele():
    assert scrie_cod("open('(', 'w')", "python") is True
    assert scrie_cod("open(str(p), 'w')", "python") is True


def test_ruby_open_fara_paranteze_cu_do():
    assert scrie_cod("File.open p, 'r' do |f| puts f.read end", "ruby") is False


def test_ruby_mod_cu_cuvant_cheie_si_flaguri_File():
    assert scrie_cod("File.open(p, mode: 'wb')", "ruby") is True
    assert scrie_cod("File.open(p, File::WRONLY|File::CREAT)", "ruby") is True
    assert scrie_cod("File.open(p, m)", "ruby") is True
    assert scrie_cod("File.open(p, mode: 'r')", "ruby") is False


def test_node_open_cu_un_singur_argument():
    assert scrie_cod("fs.openSync(p)", "node") is False


def test_literali_acolada_neinchisa():
    assert L('f"ab{x"') == ["ab"]


def test_literali_escape_necunoscut_pastrat():
    assert L(r"open('x\dy')") == ["x\\dy"]


def test_literali_prefix_de_trei_litere_nu_e_prefix():
    assert L("fbr'a\\nb'") == []
    assert L("br'a\\nb'") == ["a\\nb"]


def test_literali_prefix_la_inceputul_codului():
    assert L("r'a\\nb' r") == ["a\\nb"]


# --- tinte_cod (val 2) ---

def T_tc(cod, fam, tinte=(), comenzi=(), incert=False):
    r = garda.tinte_cod(cod, fam)
    assert sorted(r["tinte"]) == sorted(tinte), r
    assert r["comenzi"] == list(comenzi), r
    assert r["incert"] is incert, r


# (familie, cod, tinte, comenzi, incert)
CAZURI_tc = [
    # exemplele revizorului
    ("python", "import json; d=json.load(open('stare.json')); open('/private/tmp/x/o.json','w').write('x')",
     ["/private/tmp/x/o.json"], [], False),
    ("python", "import shutil; shutil.copy('graf.py','/tmp/g.py')", ["/tmp/g.py"], [], False),
    ("python", "import subprocess; subprocess.run(['python3','graf.py','reguli'])", [], ["python3 graf.py reguli"], False),
    ("python", "import os; os.system('ls graf.py')", [], ["ls graf.py"], False),
    ("python", "import pandas as pd; pd.read_csv('graf.py'); df.to_csv('/tmp/x.csv')", ["/tmp/x.csv"], [], False),
    # python
    ("python", "open('/t/a.txt', 'a').write('x')", ["/t/a.txt"], [], False),
    ("python", "open('/t/a.bin', mode='wb')", ["/t/a.bin"], [], False),
    ("python", "open(file='/t/a', mode='w')", ["/t/a"], [], False),
    ("python", "from pathlib import Path; Path('/t/a').write_text('x')", ["/t/a"], [], False),
    ("python", "Path('/t/d').mkdir(parents=True)", ["/t/d"], [], False),
    ("python", "Path('/t/a').unlink()", ["/t/a"], [], False),
    ("python", "Path('/t/a').rename('/t/b')", ["/t/a", "/t/b"], [], False),
    ("python", "import os; os.remove('/t/a'); os.makedirs('/t/d')", ["/t/a", "/t/d"], [], False),
    ("python", "os.rename('/t/a', '/t/b')", ["/t/a", "/t/b"], [], False),
    ("python", "import shutil; shutil.move('/t/a', '/t/b')", ["/t/a", "/t/b"], [], False),
    ("python", "shutil.rmtree('/t/d')", ["/t/d"], [], False),
    ("python", "shutil.copytree('src', '/t/dst')", ["/t/dst"], [], False),
    ("python", "subprocess.run('cp a b', shell=True)", [], ["cp a b"], False),
    ("python", "subprocess.check_output(['cp', 'a', 'b c'])", [], ["cp a 'b c'"], False),
    ("python", "import os, json; print(os.listdir('.')); json.dump(x, open(os.path.join('/t/x', 'o.json'), 'w'))",
     ["/t/x/o.json"], [], False),
    ("python", "open('/t/x/' + name, 'w')", ["/t/x"], [], False),
    ("python", "open(f'/tmp/x/{n}.json', 'w')", ["/tmp/x"], [], False),
    # incert (python)
    ("python", "open(p, 'w')", [], [], True),
    ("python", "open(f'{d}/o.json', 'w')", [], [], True),
    ("python", "os.remove(p)", [], [], True),
    ("python", "p.write_text('x')", [], [], True),
    ("python", "subprocess.run(cmd)", [], [], True),
    ("python", "subprocess.run(['cp', a, 'b'])", [], [], True),
    # citire pură
    ("python", "print(open('a').read())", [], [], False),
    ("node", "console.log(fs.readFileSync('a', 'utf8'))", [], [], False),
    # node
    ("node", "fs.writeFileSync('/t/o.txt', fs.readFileSync('in.txt'))", ["/t/o.txt"], [], False),
    ("node", "fs.appendFileSync('/t/o.log', 'x')", ["/t/o.log"], [], False),
    ("node", "fs.renameSync('/t/a', '/t/b')", ["/t/a", "/t/b"], [], False),
    ("node", "fs.copyFileSync('in', '/t/out')", ["/t/out"], [], False),
    ("node", "await fs.promises.writeFile('/t/o', 'x')", ["/t/o"], [], False),
    ("node", "fs.mkdirSync('/t/d', {recursive: true})", ["/t/d"], [], False),
    ("node", "fs.createWriteStream('/t/s').write('x')", ["/t/s"], [], False),
    ("node", "fs.writeFileSync(`/t/x/${n}.json`, s)", ["/t/x"], [], False),
    ("node", "fs.writeFileSync(p, s)", [], [], True),
    ("node", "const {execSync} = require('child_process'); execSync('ls graf.py')", [], ["ls graf.py"], False),
    ("node", "require('child_process').spawnSync('cp', ['a', 'b'])", [], ["cp a b"], False),
    # ruby
    ("ruby", "File.write('/t/a', 'x'); puts File.read('b')", ["/t/a"], [], False),
    ("ruby", "File.open('/t/a', 'w') { |f| f << File.read('b') }", ["/t/a"], [], False),
    ("ruby", "FileUtils.cp('a', '/t/b')", ["/t/b"], [], False),
    ("ruby", "FileUtils.mv('/t/a', '/t/b')", ["/t/a", "/t/b"], [], False),
    ("ruby", "FileUtils.rm_rf(%w[/t/a /t/b])", ["/t/a", "/t/b"], [], False),
    ("ruby", "FileUtils.mkdir_p '/t/d'", ["/t/d"], [], False),
    ("ruby", "system('ls', '-l', 'graf.py')", [], ["ls -l graf.py"], False),
    ("ruby", "x = `ls graf.py`", [], ["ls graf.py"], False),
    ("ruby", "File.write(p, 'x')", [], [], True),
    # perl
    ("perl", "open(F, '>', '/t/a'); open(G, '<', 'b'); print F 'x';", ["/t/a"], [], False),
    ("perl", 'open(F, ">/t/f"); print F "x";', ["/t/f"], [], False),
    ("perl", 'open F, ">>/t/f"; print F "x";', ["/t/f"], [], False),
    ("perl", 'unlink "/t/a"; rename("/t/b", "/t/c"); mkdir "/t/d";', ["/t/a", "/t/b", "/t/c", "/t/d"], [], False),
    ("perl", "system('ls', '-l');", [], ["ls -l"], False),
    ("perl", "my $o = `ls graf.py`;", [], ["ls graf.py"], False),
    ("perl", "my $o = qx(ls graf.py);", [], ["ls graf.py"], False),
    ("perl", "open(my $f, '>', $p);", [], [], True),
    ("perl", 'open(F, ">$f");', [], [], True),
    ("perl", "open(my $f, '<', 'graf.py'); print <$f>;", [], [], False),
]


@pytest.mark.parametrize("fam,cod,tinte,comenzi,incert", CAZURI_tc)
def test_tc_caz(fam, cod, tinte, comenzi, incert):
    T_tc(cod, fam, tinte, comenzi, incert)


def test_tc_numar():
    assert len(CAZURI_tc) >= 30


def test_tc_familie_necunoscuta_si_plafon():
    assert garda.tinte_cod("x", "cobol")["incert"] is True
    assert garda.tinte_cod("print(1)\n" * 40000, "python")["incert"] is True


@pytest.mark.parametrize("fam,cod", [
    ("python", "open(" * 10000),
    ("python", "x = open(p)\n" * 8000),
    ("python", "open(p, 'w')\n" * 5000),
    ("perl", "open " * 10000),
    ("ruby", "File.open " * 10000),
    ("node", "fs.writeFileSync(" * 10000),
])
def test_tc_perf(fam, cod):
    t = time.perf_counter()
    r = garda.tinte_cod(cod, fam)
    dt = time.perf_counter() - t
    # liniar: ~56 ms local pentru cazul cel mai greu, ~0,22 s pe mașinile GitHub (de ~4× mai lente, 18.12.2026);
    # o creștere pătratică la mărimea asta ar lua secunde, deci pragul de 1 s o prinde și nu pică din cauza mașinii
    assert dt < 1.0, dt
    assert isinstance(r["incert"], bool)


# --- comenzi_imbricate (val 2) ---

imb = garda.comenzi_imbricate


def test_imb_eval():
    assert imb("eval", ["cp", "a", "b"]) == [("cp a b", None)]
    assert imb("eval", []) == []


def test_imb_xargs_simplu():
    assert imb("xargs", ["rm"]) == [("rm __XARGS__", None)]


def test_imb_xargs_flaguri():
    assert imb("xargs", ["-n", "1", "-P", "4", "rm", "-f"]) == [("rm -f __XARGS__", None)]
    assert imb("xargs", ["-0", "-d", "\\n", "-E", "x", "-s", "9", "-L", "2", "-a", "f", "cp", "-t", "d"]) == [("cp -t d __XARGS__", None)]


def test_imb_xargs_I():
    assert imb("xargs", ["-I", "{}", "cp", "{}", "dest/"]) == [("cp __XARGS__ dest/", None)]
    assert imb("xargs", ["-I{}", "mv", "{}", "x/{}.bak"]) == [("mv __XARGS__ x/__XARGS__.bak", None)]


def test_imb_xargs_necitire():
    assert imb("xargs", ["echo"]) == []
    assert imb("xargs", ["grep", "x"]) == []
    assert imb("xargs", []) == []


def test_imb_xargs_sh():
    assert imb("xargs", ["sh", "-c", "rm $1", "_"]) == [("sh -c 'rm $1' _ __XARGS__", None)]


def test_imb_find_delete():
    assert imb("find", ["build", "-name", "*.o", "-delete"]) == [("rm -rf build", None)]


def test_imb_find_delete_implicit():
    assert imb("find", ["-name", "x", "-delete"]) == [("rm -rf .", None)]


def test_imb_find_delete_mai_multe():
    assert imb("find", ["a", "b/c", "-delete"]) == [("rm -rf a b/c", None)]


def test_imb_find_exec():
    assert imb("find", ["src", "-name", "*.c", "-exec", "rm", "{}", ";"]) == [("rm src", None)]


def test_imb_find_exec_plus_si_radacini():
    assert imb("find", ["a", "b", "-exec", "chmod", "644", "{}", "+"]) == [("chmod 644 a", None), ("chmod 644 b", None)]


def test_imb_find_exec_implicit():
    assert imb("find", ["-type", "f", "-execdir", "mv", "{}", "x", ";"]) == [("mv . x", None)]


def test_imb_find_ok_okdir_prefix():
    assert imb("find", ["d", "-ok", "rm", "{}", ";"]) == [("rm d", None)]
    assert imb("find", ["d", "-okdir", "rm", "{}/z", ";"]) == [("rm d/z", None)]


def test_imb_find_exec_apoi_alt_exec():
    assert imb("find", ["d", "-exec", "rm", "{}", ";", "-exec", "touch", "{}", ";"]) == [("rm d", None), ("touch d", None)]


def test_imb_find_exec_si_delete():
    r = imb("find", ["d", "-exec", "ls", "{}", ";", "-delete"])
    assert ("rm -rf d", None) in r and ("ls d", None) in r


def test_imb_find_fara_efect():
    assert imb("find", [".", "-name", "x", "-print"]) == []


def test_imb_timeout():
    assert imb("timeout", ["5", "cp", "a", "b"]) == [("cp a b", None)]
    assert imb("timeout", ["-s", "KILL", "-k", "2", "10", "rm", "x"]) == [("rm x", None)]
    assert imb("timeout", ["--preserve-status", "5", "rm", "x"]) == [("rm x", None)]


def test_imb_nice():
    assert imb("nice", ["-n", "10", "rm", "x"]) == [("rm x", None)]
    assert imb("nice", ["-5", "rm", "x"]) == [("rm x", None)]


def test_imb_stdbuf():
    assert imb("stdbuf", ["-oL", "-eL", "tee", "f"]) == [("tee f", None)]
    assert imb("stdbuf", ["-o", "0", "cp", "a", "b"]) == [("cp a b", None)]


def test_imb_watch_flock_nohup():
    assert imb("watch", ["-n", "2", "touch", "f"]) == [("touch f", None)]
    assert imb("flock", ["/tmp/l", "rm", "x"]) == [("rm x", None)]
    assert imb("flock", ["-w", "3", "/tmp/l", "rm", "x"]) == [("rm x", None)]
    assert imb("flock", ["/tmp/l", "-c", "rm x"]) == [("rm x", None)]
    assert imb("nohup", ["cp", "a", "b"]) == [("cp a b", None)]


def test_imb_cale_si_neprevazute():
    assert imb("/usr/bin/timeout", ["5", "rm", "x"]) == [("rm x", None)]
    assert imb("ls", ["-l"]) == []
    assert imb("timeout", ["5"]) == []


def test_imb_argumente_cu_spatii_citate():
    assert imb("nohup", ["cp", "a b", "c"]) == [("cp 'a b' c", None)]


def test_lung_intreg_prefix_de_trei_caractere():
    # `--t` (len 3) e prefix unic al lui --target-directory
    assert garda.tinte_comanda(["cp", ["--t", "D", "a"]]) == ["D"]


# --- ținte pentru mutanți (val 2) ---
def test_preproceseaza_heredoc_fara_eticheta_pe_linie_noua():
    cmd = "cat <<\nfoo\n\nbar"
    assert p(cmd) == (cmd, [])


def test_tokeni_escape_in_ghilimele_duble_si_comentariu_la_capat():
    assert tokeni('echo "a\\"bc d"') == ["echo", 'a"bc d']
    assert tokeni("a # abc") == ["a"]


def test_tc_tinte_suplimentare():
    T_ = lambda cod, fam, tinte=(), incert=False: T_tc(cod, fam, tinte, (), incert)
    T_("open(os.path.join('/t/x', name), 'w')", "python", ["/t/x"])
    T_("open('/t/{a}/x', 'w')", "python", ["/t/{a}/x"])
    T_("fs.writeFileSync(`${d}/x.json`, s)", "node", incert=True)
    T_('FileUtils.rm_rf(["/t/a", "/t/b"])', "ruby", ["/t/a", "/t/b"])
    T_("os.open('/t/a', os.O_WRONLY | os.O_CREAT)", "python", ["/t/a"])
    T_("shutil.unpack_archive('a.zip', '/t/d')", "python", ["/t/d"])
    T_("rmtree('/t/d')", "python", ["/t/d"])
    T_("copyfile('a', '/t/b')", "python", ["/t/b"])
    T_("sqlite3.connect('/t/db')", "python", ["/t/db"])
    T_("urllib.request.urlretrieve('u', '/t/a')", "python", ["/t/a"])
    T_("fs.openSync('/t/a', 'w')", "node", ["/t/a"])
    T_("fs.copyFileSync('a', '/t/b')", "node", ["/t/b"])
    T_("File.symlink('a', '/t/l')", "ruby", ["/t/l"])
    T_("Dir.mkdir('/t/d')", "ruby", ["/t/d"])
    T_("open(F, '>', '/t/a')", "perl", ["/t/a"])


def test_scrie_cod_apel_neinchis():
    assert scrie_cod("open(p, 'w'", "python") is True
    assert scrie_cod("fs.writeFileSync(p, ", "node") is True


# --- ținte pentru mutanți (val 3) ---
def test_preproceseaza_ghilimele_duble_cu_apostrof_inauntru():
    assert p("echo \"a'b\" <<EOF\nx\nEOF") == ("echo \"a'b\" <<EOF\n", ["x"])


def test_tc_val3():
    t = lambda cod, fam, tinte=(), comenzi=(), incert=False: T_tc(cod, fam, tinte, comenzi, incert)
    t("open('/t/a','w') # x(", "python", ["/t/a"])
    t("fs.writeFileSync('/t/a','x') // x(", "node", ["/t/a"])
    t("FileUtils.mkdir_p '/t/d' unless File.exist?('/t/d')", "ruby", ["/t/d"])
    t('unlink "/t/a" if $x;', "perl", ["/t/a"])
    t("shutil.which('ls')", "python")
    t("tf.extractall('/t/d')", "python", ["/t/d"])
    t("p.rename('/t/b')", "python", incert=True)
    t("str(x).replace('a')", "python", incert=True)
    t("df.rename('a','b')", "python")
    t("Bun.write('/t/a','x')", "node", ["/t/a"])
    t("fs.openSync('/t/a')", "node")
    t("FileUtils.chmod(0644, '/t/a')", "ruby", ["/t/a"])
    t("File.chmod(0644, '/t/a')", "ruby", ["/t/a"])
    t("tempfile.mkdtemp(dir='/t/d')", "python", ["/t/d"])
    t("x = %x(ls graf.py)", "ruby", comenzi=["ls graf.py"])
    t("%x(ls", "ruby", incert=True)
    t("qx(ls", "perl", incert=True)


def test_plafon_exact():
    n = garda.PLAFON
    assert garda.tinte_cod("#" * n, "python")["incert"] is False
    assert garda.tinte_cod("#" * (n + 1), "python")["incert"] is True
    assert scrie_cod("#" * n, "python") is False
    assert scrie_cod("a" * (n + 1), "python") is True


def test_tinte_comanda_val3():
    tc = garda.tinte_comanda
    assert tc(["mktemp", ["--tmpdir=/t/d", "x.XXXX"]]) == ["/t/d/x.XXXX"]
    assert tc(["mktemp", ["--tmpdir", "x.XXXX"]]) == []
    assert tc(["tar", ["--extract", "--to-stdout", "-f", "a.tar"]]) == []
    assert tc(["git", ["-C"]]) == []
    assert tc(["git", ["--work-tree=W", "checkout", "x"]]) == ["."]


def test_tinte_bash_redirectie_la_capat():
    assert garda.tinte_bash("echo x >", "/tmp") == []
