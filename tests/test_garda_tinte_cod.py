"""Țintele codului inline al interpretoarelor (`tinte_cod`, 0.6.9): argumentele-țintă literale ale apelurilor de scriere,
comenzile lansate, `incert` la ținte din variabile, argumentele prin cuvânt cheie, performanța pe intrări patologice.
Cazurile care omoară mutanții supraviețuitori ai rundei de mutanți din PR #100."""
import importlib.util
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer_tc", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)
tinte_cod = garda.tinte_cod

import time

import pytest



def T(cod, fam, tinte=(), comenzi=(), incert=False):
    r = tinte_cod(cod, fam)
    assert sorted(r["tinte"]) == sorted(tinte), r
    assert r["comenzi"] == list(comenzi), r
    assert r["incert"] is incert, r


# (familie, cod, tinte, comenzi, incert)
CAZURI = [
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


CAZURI += [
    # cuvinte cheie (val. 3)
    ("python", "Path('/t/a').rename(target='/t/b')", ["/t/a", "/t/b"], [], False),
    ("python", "Path('/t/a').replace(target=b)", ["/t/a"], [], True),
    ("python", "Path('/t/a').rename(foo=b); open('/t/z', 'w')", ["/t/a", "/t/z"], [], True),
    ("python", "x.rename(target='/t/b')", [], [], True),
    ("python", "x.rename('/t/b')", [], [], True),
    ("python", "df.rename(columns={'a': 'b'}); open('/t/a', 'w')", ["/t/a"], [], False),
    ("python", "shutil.copy(src='a', dst='/t/b')", ["/t/b"], [], False),
    ("python", "shutil.copy(src=a, dst=b)", [], [], True),
    ("python", "shutil.move('a', dst='/t/b')", ["a", "/t/b"], [], False),
    ("python", "os.rename(src='/t/a', dst='/t/b')", ["/t/a", "/t/b"], [], False),
    ("python", "os.remove(path='/t/a')", ["/t/a"], [], False),
    ("python", "os.remove(path=p)", [], [], True),
    ("python", "shutil.rmtree(path='/t/d')", ["/t/d"], [], False),
    ("python", "os.system(command='ls x')", [], ["ls x"], False),
    ("python", "json.dump(x, fp=open('/t/a', 'w'))", ["/t/a"], [], False),
    ("python", "np.save(file='/t/a.npy', arr=x)", ["/t/a.npy"], [], False),
    # mutanți supraviețuitori (s7/s11)
    ("python", "open(  # )\n  '/t/a', 'w')", ["/t/a"], [], False),                       # comentariu # cu ')' la capăt
    ("node", "fs.writeFileSync( // )\n '/t/a', 'x')", ["/t/a"], [], False),               # comentariu //
    ("node", "fs.writeFileSync( /* ) */ '/t/a', 'x')", ["/t/a"], [], False),               # comentariu /* */
    ("node", "require('child_process').spawnSync('echo hi', [])", [], ["echo hi"], False),   # un singur element: fără ghilimele
    ("node", "execFileSync('ls', {cwd: '.'})", [], ["ls"], False),                         # al doilea arg obiect, nu listă
    ("node", "require('child_process').spawnSync('cp', ['a', 'b'], {cwd: '/t'})", [], ["cp a b"], False),
    ("node", "fs.openSync('/t/a'); fs.writeFileSync('/t/b', 'x')", ["/t/b"], [], False),   # open fără flag: fără IndexError
    ("python", "shutil.which('x'); open('/t/a', 'w')", ["/t/a"], [], False),
    ("python", "x.rename('/t/b'); open('/t/z', 'w')", ["/t/z"], [], True),
    ("python", "x.rename(); open('/t/z', 'w')", ["/t/z"], [], False),
    ("python", "x.rename('a', b=1); open('/t/z', 'w')", ["/t/z"], [], False),
    ("node", "function mkdir(x) {}; mkdir('/t/a'); fs.writeFileSync('/t/z', 'x')", ["/t/z"], [], False),
    ("python", "shutil.frobnicate('/t/a')", [], [], True),
    ("python", "open('/t/a', 'w'); print(", ["/t/a"], [], False),
    ("ruby", "FileUtils.chmod(0644, %w[/t/a /t/b])", ["/t/a", "/t/b"], [], False),
    ("ruby", "File.write('/t/z', 'x'); FileUtils.rm_rf %w[/t/a /t/b", ["/t/z"], [], True),
    ("ruby", "File.write('/t/a', 'x'); File.mktmpdir", ["/t/a"], [], True),
    ("ruby", "Dir.mktmpdir('p', dir: '/t/d')", ["/t/d"], [], False),
    ("ruby", "Dir.mktmpdir('p', '/t/e')", ["/t/e"], [], False),
    ("ruby", "File.write('/t/a', Time.now.to_s + JSON.generate(x))", ["/t/a"], [], False),
    ("ruby", "File.write('/t/a', 'x'); %x(ls #{d})", ["/t/a"], [], True),
    ("ruby", "File.write('/t/a', 'x'); %x(ls", ["/t/a"], [], True),
    ("ruby", "x = `ls a`; y = `ls b`", [], ["ls a", "ls b"], False),
    ("perl", "my $a = `ls a`; my $b = `ls b`;", [], ["ls a", "ls b"], False),
    ("perl", "unlink '/t/a'; my $x = `ls", ["/t/a"], [], True),
    ("perl", "unlink '/t/a'; my $x = qx(ls", ["/t/a"], [], True),
    ("perl", 'open(F, ">$f"); unlink "/t/a"', ["/t/a"], [], True),
    ("perl", 'open(F, ">/t/d/$n"); print F 1', ["/t/d"], [], False),
    ("perl", "open(F, '>-'); unlink '/t/a'", ["/t/a"], [], False),
    ("perl", 'open(F, ">&STDOUT"); unlink "/t/a"', ["/t/a"], [], False),
    ("perl", 'open(F, ">"); unlink "/t/a"', ["/t/a"], [], True),
    ("perl", 'open(F, "+</t/z");', ["/t/z"], [], False),
    ("perl", 'open(P, "ls -l |");', [], ["ls -l"], False),
    ("perl", 'open(P, "| tee x");', [], ["tee x"], False),
]


@pytest.mark.parametrize("fam,cod,tinte,comenzi,incert", CAZURI)
def test_caz(fam, cod, tinte, comenzi, incert):
    T(cod, fam, tinte, comenzi, incert)


def test_numar():
    assert len(CAZURI) >= 30


def test_familie_necunoscuta_si_plafon():
    assert tinte_cod("x", "cobol")["incert"] is True
    assert tinte_cod("print(1)\n" * 40000, "python")["incert"] is True


@pytest.mark.parametrize("fam,cod", [
    ("python", "open(" * 10000),
    ("python", "x = open(p)\n" * 8000),
    ("python", "open(p, 'w')\n" * 5000),
    ("perl", "open " * 10000),
    ("ruby", "File.open " * 10000),
    ("node", "fs.writeFileSync(" * 10000),
])
def test_perf(fam, cod):
    t = time.perf_counter()
    r = tinte_cod(cod, fam)
    dt = time.perf_counter() - t
    assert dt < 0.2, dt  # ținta 50 ms; marjă pentru încărcarea mașinii
    assert isinstance(r["incert"], bool)
